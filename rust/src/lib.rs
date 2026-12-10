#![cfg_attr(not(test), no_std)]

use core::ffi::c_void;
#[cfg(not(test))]
use core::ffi::{c_char, c_int};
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

// CPython C API bindings used by the opt-in AST location fixer. This object is
// linked into the native extension, where the Python runtime resolves these
// symbols. Unit-test builds omit this section so the Rust core remains testable
// without linking a Python interpreter.
#[cfg(not(test))]
#[repr(C)]
pub struct PyObject {
    _private: [u8; 0],
}

#[cfg(not(test))]
extern "C" {
    fn PyObject_GetAttrString(object: *mut PyObject, name: *const c_char) -> *mut PyObject;
    fn PyObject_SetAttrString(
        object: *mut PyObject,
        name: *const c_char,
        value: *mut PyObject,
    ) -> c_int;
    fn PyObject_CallOneArg(callable: *mut PyObject, argument: *mut PyObject) -> *mut PyObject;
    fn PyIter_Next(iterator: *mut PyObject) -> *mut PyObject;
    fn PySequence_Contains(sequence: *mut PyObject, value: *mut PyObject) -> c_int;
    fn PyLong_AsSsize_t(value: *mut PyObject) -> isize;
    fn PyLong_FromSsize_t(value: isize) -> *mut PyObject;
    fn PyUnicode_FromString(value: *const c_char) -> *mut PyObject;
    fn PyErr_Occurred() -> *mut PyObject;
    fn PyErr_Clear();
    fn PyErr_ExceptionMatches(exception: *mut PyObject) -> c_int;
    fn PyErr_SetString(exception: *mut PyObject, message: *const c_char);
    fn Py_DecRef(object: *mut PyObject);
    fn Py_EnterRecursiveCall(where_: *const c_char) -> c_int;
    fn Py_LeaveRecursiveCall();

    static mut PyExc_AttributeError: *mut PyObject;
    static mut PyExc_TypeError: *mut PyObject;
    static mut PyExc_OverflowError: *mut PyObject;
}

#[cfg(not(test))]
struct PyOwned(*mut PyObject);

#[cfg(not(test))]
impl PyOwned {
    unsafe fn new(object: *mut PyObject) -> Result<Self, ()> {
        if object.is_null() {
            Err(())
        } else {
            Ok(Self(object))
        }
    }
}

#[cfg(not(test))]
impl Drop for PyOwned {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe {
                Py_DecRef(self.0);
            }
        }
    }
}

#[cfg(not(test))]
struct RecursionGuard;

#[cfg(not(test))]
impl Drop for RecursionGuard {
    fn drop(&mut self) {
        unsafe {
            Py_LeaveRecursiveCall();
        }
    }
}

#[cfg(not(test))]
enum LongAttribute {
    Value(isize),
    Missing,
    Error,
}

#[cfg(not(test))]
unsafe fn is_caught_location_error() -> bool {
    let attribute_error = unsafe { PyErr_ExceptionMatches(PyExc_AttributeError) } != 0;
    let type_error = unsafe { PyErr_ExceptionMatches(PyExc_TypeError) } != 0;

    if attribute_error || type_error {
        unsafe {
            PyErr_Clear();
        }
        true
    } else {
        false
    }
}

#[cfg(not(test))]
unsafe fn read_long_attribute(object: *mut PyObject, name: *const c_char) -> LongAttribute {
    let value = unsafe { PyObject_GetAttrString(object, name) };

    if value.is_null() {
        return if unsafe { is_caught_location_error() } {
            LongAttribute::Missing
        } else {
            LongAttribute::Error
        };
    }

    let value = PyOwned(value);
    let result = unsafe { PyLong_AsSsize_t(value.0) };

    if !unsafe { PyErr_Occurred() }.is_null() {
        return if unsafe { is_caught_location_error() } {
            LongAttribute::Missing
        } else {
            LongAttribute::Error
        };
    }

    LongAttribute::Value(result)
}

#[cfg(not(test))]
unsafe fn write_long_attribute(
    object: *mut PyObject,
    name: *const c_char,
    value: isize,
) -> Result<(), ()> {
    let value = unsafe { PyLong_FromSsize_t(value) };
    let value = unsafe { PyOwned::new(value) }?;

    if unsafe { PyObject_SetAttrString(object, name, value.0) } != 0 {
        return Err(());
    }

    Ok(())
}

#[cfg(not(test))]
unsafe fn checked_location_add(left: isize, right: isize) -> Result<isize, ()> {
    match left.checked_add(right) {
        Some(value) => Ok(value),
        None => {
            unsafe {
                PyErr_SetString(
                    PyExc_OverflowError,
                    b"AST location integer overflow\0".as_ptr().cast(),
                );
            }
            Err(())
        }
    }
}

#[cfg(not(test))]
unsafe fn set_start_location(
    node: *mut PyObject,
    line: isize,
    column: isize,
) -> Result<(isize, isize), ()> {
    unsafe {
        write_long_attribute(node, b"lineno\0".as_ptr().cast(), line)?;
        write_long_attribute(node, b"col_offset\0".as_ptr().cast(), column)?;
    }

    Ok((line, column))
}

#[cfg(not(test))]
unsafe fn set_end_location(
    node: *mut PyObject,
    line: isize,
    column: isize,
) -> Result<(isize, isize), ()> {
    unsafe {
        write_long_attribute(node, b"end_lineno\0".as_ptr().cast(), line)?;
        write_long_attribute(node, b"end_col_offset\0".as_ptr().cast(), column)?;
    }

    Ok((line, column))
}

#[cfg(not(test))]
unsafe fn visit_ast_children(
    node: *mut PyObject,
    iter_child_nodes: *mut PyObject,
    lineno_attribute: *mut PyObject,
    line_delta: isize,
    first_line_col_delta: isize,
    rest_line_col_delta: isize,
    inherited_line: isize,
    inherited_column: isize,
    mut end: Option<(isize, isize)>,
) -> Result<Option<(isize, isize)>, ()> {
    let iterator = unsafe { PyObject_CallOneArg(iter_child_nodes, node) };
    let iterator = unsafe { PyOwned::new(iterator) }?;

    loop {
        let child = unsafe { PyIter_Next(iterator.0) };

        if child.is_null() {
            if !unsafe { PyErr_Occurred() }.is_null() {
                return Err(());
            }
            break;
        }

        let child = PyOwned(child);
        let child_end = unsafe {
            fix_ast_node(
                child.0,
                iter_child_nodes,
                lineno_attribute,
                line_delta,
                first_line_col_delta,
                rest_line_col_delta,
                inherited_line,
                inherited_column,
            )
        }?;

        if let (Some(current), Some(candidate)) = (end.as_mut(), child_end) {
            if candidate > *current {
                *current = candidate;
            }
        }
    }

    Ok(end)
}

#[cfg(not(test))]
unsafe fn fix_ast_node(
    node: *mut PyObject,
    iter_child_nodes: *mut PyObject,
    lineno_attribute: *mut PyObject,
    line_delta: isize,
    first_line_col_delta: isize,
    rest_line_col_delta: isize,
    inherited_line: isize,
    inherited_column: isize,
) -> Result<Option<(isize, isize)>, ()> {
    if unsafe { Py_EnterRecursiveCall(b" while fixing AST locations\0".as_ptr().cast()) } != 0 {
        return Err(());
    }

    let _recursion_guard = RecursionGuard;

    let attributes = unsafe { PyObject_GetAttrString(node, b"_attributes\0".as_ptr().cast()) };
    let attributes = unsafe { PyOwned::new(attributes) }?;
    let has_lineno = unsafe { PySequence_Contains(attributes.0, lineno_attribute) };

    if has_lineno < 0 {
        return Err(());
    }

    if has_lineno == 0 {
        unsafe {
            visit_ast_children(
                node,
                iter_child_nodes,
                lineno_attribute,
                line_delta,
                first_line_col_delta,
                rest_line_col_delta,
                inherited_line,
                inherited_column,
                None,
            )?;
        }
        return Ok(None);
    }

    let (line, column) = match unsafe { read_long_attribute(node, b"lineno\0".as_ptr().cast()) } {
        LongAttribute::Value(line) => {
            match unsafe { read_long_attribute(node, b"col_offset\0".as_ptr().cast()) } {
                LongAttribute::Value(column) => {
                    let column_delta = if line == 1 {
                        first_line_col_delta
                    } else {
                        rest_line_col_delta
                    };
                    let new_column = unsafe { checked_location_add(column, column_delta) }?;
                    let new_line = unsafe { checked_location_add(line, line_delta) }?;

                    unsafe {
                        write_long_attribute(node, b"col_offset\0".as_ptr().cast(), new_column)?;
                        write_long_attribute(node, b"lineno\0".as_ptr().cast(), new_line)?;
                    }

                    (new_line, new_column)
                }
                LongAttribute::Missing => unsafe {
                    set_start_location(node, inherited_line, inherited_column)?
                },
                LongAttribute::Error => return Err(()),
            }
        }
        LongAttribute::Missing => unsafe {
            set_start_location(node, inherited_line, inherited_column)?
        },
        LongAttribute::Error => return Err(()),
    };

    let (end_line, end_column) = match unsafe {
        read_long_attribute(node, b"end_lineno\0".as_ptr().cast())
    } {
        LongAttribute::Value(end_line) => {
            match unsafe { read_long_attribute(node, b"end_col_offset\0".as_ptr().cast()) } {
                LongAttribute::Value(end_column) => {
                    let column_delta = if end_line == 1 {
                        first_line_col_delta
                    } else {
                        rest_line_col_delta
                    };
                    let new_end_column = unsafe { checked_location_add(end_column, column_delta) }?;
                    let new_end_line = unsafe { checked_location_add(end_line, line_delta) }?;

                    unsafe {
                        write_long_attribute(
                            node,
                            b"end_col_offset\0".as_ptr().cast(),
                            new_end_column,
                        )?;
                        write_long_attribute(node, b"end_lineno\0".as_ptr().cast(), new_end_line)?;
                    }

                    (new_end_line, new_end_column)
                }
                LongAttribute::Missing => unsafe { set_end_location(node, line, column)? },
                LongAttribute::Error => return Err(()),
            }
        }
        LongAttribute::Missing => unsafe { set_end_location(node, line, column)? },
        LongAttribute::Error => return Err(()),
    };

    let end = match unsafe {
        visit_ast_children(
            node,
            iter_child_nodes,
            lineno_attribute,
            line_delta,
            first_line_col_delta,
            rest_line_col_delta,
            line,
            column,
            Some((end_line, end_column)),
        )?
    } {
        Some(end) => end,
        None => return Err(()),
    };

    unsafe {
        write_long_attribute(node, b"end_lineno\0".as_ptr().cast(), end.0)?;
        write_long_attribute(node, b"end_col_offset\0".as_ptr().cast(), end.1)?;
    }

    Ok(Some(end))
}

/// Applies Ren'Py's line and column adjustments to a CPython AST in place.
///
/// # Safety
///
/// node must be a live CPython AST object, iter_child_nodes must be the
/// ast.iter_child_nodes callable, and both objects must remain alive for the
/// duration of this call. The caller must hold the Python GIL.
#[cfg(not(test))]
#[no_mangle]
pub unsafe extern "C" fn rustyren_fix_locations(
    node: *mut PyObject,
    iter_child_nodes: *mut PyObject,
    line_delta: isize,
    first_line_col_delta: isize,
    rest_line_col_delta: isize,
) -> c_int {
    if node.is_null() || iter_child_nodes.is_null() {
        unsafe {
            PyErr_SetString(
                PyExc_TypeError,
                b"rustyren_fix_locations received a null Python object\0"
                    .as_ptr()
                    .cast(),
            );
        }
        return -1;
    }

    let lineno_attribute = unsafe { PyUnicode_FromString(b"lineno\0".as_ptr().cast()) };
    let lineno_attribute = match unsafe { PyOwned::new(lineno_attribute) } {
        Ok(value) => value,
        Err(()) => return -1,
    };

    let inherited_line = match unsafe { checked_location_add(1, line_delta) } {
        Ok(value) => value,
        Err(()) => return -1,
    };

    match unsafe {
        fix_ast_node(
            node,
            iter_child_nodes,
            lineno_attribute.0,
            line_delta,
            first_line_col_delta,
            rest_line_col_delta,
            inherited_line,
            first_line_col_delta,
        )
    } {
        Ok(_) => 0,
        Err(()) => -1,
    }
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
