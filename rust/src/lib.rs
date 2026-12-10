#![cfg_attr(not(test), no_std)]

use core::ffi::c_void;
use core::ptr;

const FNV32_OFFSET: u32 = 0x811c9dc5;
const FNV32_PRIME: u32 = 0x01000193;
const FNV64_OFFSET: u64 = 0xcbf29ce484222325;
const FNV64_PRIME: u64 = 0x100000001b3;

/// Computes Ren'Py's stable FNV-1a 32-bit hash over Unicode code points.
pub fn hash32_codepoints(codepoints: &[u32]) -> u32 {
    let mut hash = FNV32_OFFSET;

    for &codepoint in codepoints {
        hash ^= codepoint;
        hash = hash.wrapping_mul(FNV32_PRIME);
    }

    hash
}

/// Computes Ren'Py's stable FNV-1a 64-bit hash over Unicode code points.
pub fn hash64_codepoints(codepoints: &[u32]) -> u64 {
    let mut hash = FNV64_OFFSET;

    for &codepoint in codepoints {
        hash ^= u64::from(codepoint);
        hash = hash.wrapping_mul(FNV64_PRIME);
    }

    hash
}

/// Hashes CPython's compact Unicode storage without allocating or transcoding.
///
/// The kind argument is the value returned by CPython's PyUnicode_KIND (1, 2, or 4).
///
/// # Safety
///
/// data must point to length elements in CPython's Unicode storage format
/// selected by kind. The storage must be aligned to the element width implied
/// by kind. The caller must keep the owning Python string alive for the
/// duration of this call.
#[no_mangle]
pub unsafe extern "C" fn rustyren_hash32(data: *const c_void, length: isize, kind: i32) -> u32 {
    let mut hash = FNV32_OFFSET;

    if length <= 0 || data.is_null() {
        return hash;
    }

    let length = length as usize;

    match kind {
        1 => {
            let data = data.cast::<u8>();
            for index in 0..length {
                hash ^= unsafe { ptr::read(data.add(index)) } as u32;
                hash = hash.wrapping_mul(FNV32_PRIME);
            }
        }
        2 => {
            let data = data.cast::<u16>();
            for index in 0..length {
                hash ^= u32::from(unsafe { ptr::read(data.add(index)) });
                hash = hash.wrapping_mul(FNV32_PRIME);
            }
        }
        4 => {
            let data = data.cast::<u32>();
            for index in 0..length {
                hash ^= unsafe { ptr::read(data.add(index)) };
                hash = hash.wrapping_mul(FNV32_PRIME);
            }
        }
        _ => return FNV32_OFFSET,
    }

    hash
}

/// Hashes CPython's compact Unicode storage without allocating or transcoding.
///
/// The kind argument is the value returned by CPython's PyUnicode_KIND (1, 2, or 4).
///
/// # Safety
///
/// data must point to length elements in CPython's Unicode storage format
/// selected by kind. The storage must be aligned to the element width implied
/// by kind. The caller must keep the owning Python string alive for the
/// duration of this call.
#[no_mangle]
pub unsafe extern "C" fn rustyren_hash64(data: *const c_void, length: isize, kind: i32) -> u64 {
    let mut hash = FNV64_OFFSET;

    if length <= 0 || data.is_null() {
        return hash;
    }

    let length = length as usize;

    match kind {
        1 => {
            let data = data.cast::<u8>();
            for index in 0..length {
                hash ^= u64::from(unsafe { ptr::read(data.add(index)) });
                hash = hash.wrapping_mul(FNV64_PRIME);
            }
        }
        2 => {
            let data = data.cast::<u16>();
            for index in 0..length {
                hash ^= u64::from(unsafe { ptr::read(data.add(index)) });
                hash = hash.wrapping_mul(FNV64_PRIME);
            }
        }
        4 => {
            let data = data.cast::<u32>();
            for index in 0..length {
                hash ^= u64::from(unsafe { ptr::read(data.add(index)) });
                hash = hash.wrapping_mul(FNV64_PRIME);
            }
        }
        _ => return FNV64_OFFSET,
    }

    hash
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fnv1a_known_vectors_match_renpy() {
        assert_eq!(hash32_codepoints(&[]), 0x811c9dc5);
        assert_eq!(hash64_codepoints(&[]), 0xcbf29ce484222325);
        assert_eq!(hash32_codepoints(&[u32::from(b'a')]), 0xe40c292c);
        assert_eq!(hash64_codepoints(&[u32::from(b'a')]), 0xaf63dc4c8601ec8c);
        assert_eq!(
            hash32_codepoints(&[
                u32::from(b'f'),
                u32::from(b'o'),
                u32::from(b'o'),
                u32::from(b'b'),
                u32::from(b'a'),
                u32::from(b'r'),
            ]),
            0xbf9cf968
        );
        assert_eq!(
            hash64_codepoints(&[
                u32::from(b'f'),
                u32::from(b'o'),
                u32::from(b'o'),
                u32::from(b'b'),
                u32::from(b'a'),
                u32::from(b'r'),
            ]),
            0x85944171f73967e8
        );
        assert_eq!(hash32_codepoints(&[0x00e9]), 0x6c0b6c44);
        assert_eq!(hash64_codepoints(&[0x00e9]), 0xaf64644c8602d3a4);
        assert_eq!(hash32_codepoints(&[0x1f600]), 0x0650a71f);
        assert_eq!(hash64_codepoints(&[0x1f600]), 0xb115bd4c88e32ddf);
        assert_eq!(hash32_codepoints(&[0xd800]), 0x0481d51f);
        assert_eq!(hash64_codepoints(&[0xd800]), 0xb03bbd4c8770bfdf);
    }

    #[test]
    fn c_abi_handles_empty_invalid_and_null_inputs() {
        let invalid_kind = [0_u8];

        unsafe {
            assert_eq!(
                rustyren_hash32(invalid_kind.as_ptr().cast(), 1, 3),
                FNV32_OFFSET
            );
            assert_eq!(
                rustyren_hash64(invalid_kind.as_ptr().cast(), 1, 3),
                FNV64_OFFSET
            );
            assert_eq!(rustyren_hash32(core::ptr::null(), -1, 1), FNV32_OFFSET);
            assert_eq!(rustyren_hash64(core::ptr::null(), -1, 1), FNV64_OFFSET);
            assert_eq!(rustyren_hash32(core::ptr::null(), 1, 1), FNV32_OFFSET);
            assert_eq!(rustyren_hash64(core::ptr::null(), 1, 1), FNV64_OFFSET);
            assert_eq!(rustyren_hash32(core::ptr::null(), 0, 99), FNV32_OFFSET);
            assert_eq!(rustyren_hash64(core::ptr::null(), 0, 99), FNV64_OFFSET);
        }
    }

    #[test]
    fn c_abi_reads_all_cpython_unicode_kinds() {
        let ascii = *b"a";
        let bmp = [0x00e9_u16];
        let non_bmp = [0x1f600_u32];
        let surrogate = [0xd800_u16];

        unsafe {
            assert_eq!(rustyren_hash32(core::ptr::null(), 0, 1), 0x811c9dc5);
            assert_eq!(rustyren_hash64(core::ptr::null(), 0, 1), 0xcbf29ce484222325);
            assert_eq!(rustyren_hash32(ascii.as_ptr().cast(), 1, 1), 0xe40c292c);
            assert_eq!(
                rustyren_hash64(ascii.as_ptr().cast(), 1, 1),
                0xaf63dc4c8601ec8c
            );
            assert_eq!(rustyren_hash32(bmp.as_ptr().cast(), 1, 2), 0x6c0b6c44);
            assert_eq!(
                rustyren_hash64(bmp.as_ptr().cast(), 1, 2),
                0xaf64644c8602d3a4
            );
            assert_eq!(rustyren_hash32(non_bmp.as_ptr().cast(), 1, 4), 0x0650a71f);
            assert_eq!(
                rustyren_hash64(non_bmp.as_ptr().cast(), 1, 4),
                0xb115bd4c88e32ddf
            );
            assert_eq!(rustyren_hash32(surrogate.as_ptr().cast(), 1, 2), 0x0481d51f);
            assert_eq!(
                rustyren_hash64(surrogate.as_ptr().cast(), 1, 2),
                0xb03bbd4c8770bfdf
            );
        }
    }
}
