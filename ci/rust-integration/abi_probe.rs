#![no_std]

// Minimal integration probe only. This is not engine code.
#[no_mangle]
pub extern "C" fn rustyren_abi_probe(value: u32) -> u32 {
    value.wrapping_add(1)
}
