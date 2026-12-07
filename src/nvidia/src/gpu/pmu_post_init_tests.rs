use super::*;
use crate::gpu::{pmu_command_memory::CommandMemory, pmu_init::Queue};

extern crate std;
use std::{string::String, vec::Vec};

#[derive(Default)]
struct Fixture {
    trace: Vec<&'static str>,
    firmware_timer: bool,
    delegates: bool,
    queue_error: u32,
    notify_error: u32,
    timer: [u8; 20],
    value: u16,
    power: u8,
}

impl Services for Fixture {
    fn refresh_metadata(&mut self) -> Result<(), NvStatus> {
        self.trace.push("metadata");
        Ok(())
    }
    fn uses_firmware_timer_config(&mut self) -> Result<bool, NvStatus> {
        Ok(self.firmware_timer)
    }
    fn publish_timer_config(&mut self, config: [u8; 20]) -> Result<(), NvStatus> {
        self.trace.push("timer");
        self.timer = config;
        Ok(())
    }
    fn report_invalid_timer_config(&mut self) {
        self.trace.push("timer_invalid");
    }
    fn install_queues(&mut self, _: &mut Init) -> Result<ExecutedStatus, NvStatus> {
        self.trace.push("queues");
        Ok(ExecutedStatus::completed(NvStatus(self.queue_error)))
    }
    fn update_falcon_value(&mut self, value: u16) -> Result<(), NvStatus> {
        self.trace.push("value");
        self.value = value;
        Ok(())
    }
    fn delegate_client_notification(&mut self) -> Result<bool, NvStatus> {
        self.trace.push("delegate");
        Ok(self.delegates)
    }
    fn notify_clients(&mut self) -> Result<ExecutedStatus, NvStatus> {
        self.trace.push("notify");
        Ok(ExecutedStatus::completed(NvStatus(self.notify_error)))
    }
    fn publish_power_ready(&mut self, _: PowerReady) -> Result<(), NvStatus> {
        self.power = 4;
        Ok(())
    }
}

fn init(timer_config: Option<[u8; 20]>) -> Init {
    Init {
        queues: [Queue {
            index: 0,
            physical_index: 0,
            offset: 0,
            bytes: 32,
        }; 3],
        command_memory: CommandMemory::new(0x100, 128).unwrap(),
        falcon_value: 0x1234,
        timer_config,
    }
}

#[test]
fn late_failure_retains_falcon_state_without_allowing_runtime_dispatch() {
    let mut boot = Boot::default();
    let mut ops = Fixture {
        notify_error: 0x40,
        ..Fixture::default()
    };
    let status = boot.accept(init(None), PowerReady::Host, &mut ops).unwrap();
    assert_eq!(status.status(), NvStatus(0x40));
    assert_eq!(boot.phase(), Phase::Failed(NvStatus(0x40)));
    assert!(boot.lifecycle(false).falcon_initialized);
    assert_eq!(boot.runtime_state().err(), Some(NvStatus(0x40)));
    assert_eq!(
        boot.init
            .as_ref()
            .unwrap()
            .command_memory
            .largest_free_bytes(),
        128
    );
    assert!(boot.accept(init(None), PowerReady::Host, &mut ops).is_err());
}

#[test]
#[ignore = "requires the original PMU post-INIT instruction transcript"]
fn compare_original_pmu_post_init() {
    let path = std::env::var_os("NV_RS_PMU_POST_INIT_ORACLE").unwrap();
    let data: String = std::fs::read_to_string(path).unwrap();
    let mut cases = 0;
    for row in data.lines() {
        let (input, events) = row.split_once(';').unwrap();
        let (words, timer) = input.rsplit_once(' ').unwrap();
        let fields: Vec<_> = words
            .split_whitespace()
            .map(|word| u32::from_str_radix(word, 16).unwrap())
            .collect();
        let [firmware_timer, invalid_timer, gsp, delegates, queue_error, notify_error, status, stage, initialized, value, power] =
            fields.as_slice()
        else {
            panic!("invalid post-INIT row");
        };
        let mut config = core::array::from_fn(|index| index as u8 + 1);
        config[0xa] = if *invalid_timer != 0 { 0x80 } else { 2 };
        let route = if *gsp != 0 {
            PowerReady::Gsp
        } else {
            PowerReady::Host
        };
        let mut ops = Fixture {
            firmware_timer: *firmware_timer != 0,
            delegates: *delegates != 0,
            queue_error: *queue_error,
            notify_error: *notify_error,
            ..Fixture::default()
        };
        let mut boot = Boot::default();
        let done = boot.accept(init(Some(config)), route, &mut ops).unwrap();
        assert_eq!(done.status().0, *status, "{row}");
        let phase = if *stage == 4 {
            Phase::Complete
        } else {
            Phase::Failed(NvStatus(*status))
        };
        assert_eq!(boot.phase(), phase, "{row}");
        assert_eq!(
            u32::from(boot.lifecycle(false).falcon_initialized),
            *initialized,
            "{row}"
        );
        assert_eq!(u32::from(ops.power), *power, "{row}");
        assert_eq!(u32::from(ops.value), *value, "{row}");
        for (index, actual) in ops.timer.into_iter().enumerate() {
            assert_eq!(
                actual,
                u8::from_str_radix(&timer[index * 2..index * 2 + 2], 16).unwrap(),
                "{row}"
            );
        }
        assert_eq!(ops.trace.join(" "), events, "{row}");
        cases += 1;
    }
    assert_eq!(cases, 36);
}

/// I6: the INIT-time gate suppresses only the VOLT SET RPC. The group posts
/// and VOLT_LOAD run before the `apply_set` branch in
/// `runtime_pmu_volt_init_and_scale`; this helper decides the branch.
#[test]
fn volt_gate_blocks_only_set_rpc() {
    // Gate 0: the SET is suppressed; the groups are not parameterized.
    assert!(!init_apply_set(false, false));
    // Gate 1: the SET is applied.
    assert!(init_apply_set(false, true));
    // The late placement never applies the SET.
    assert!(!init_apply_set(true, true));
    assert!(!init_apply_set(true, false));
}
