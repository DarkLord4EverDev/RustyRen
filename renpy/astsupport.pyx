# Copyright 2004-2026 Tom Rothamel <pytom@bishoujo.us>
#
# Permission is hereby granted, free of charge, to any person
# obtaining a copy of this software and associated documentation files
# (the "Software"), to deal in the Software without restriction,
# including without limitation the rights to use, copy, modify, merge,
# publish, distribute, sublicense, and/or sell copies of the Software,
# and to permit persons to whom the Software is furnished to do so,
# subject to the following conditions:
#
# The above copyright notice and this permission notice shall be
# included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
# MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
# LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
# OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
# WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.


import cython
from cpython.object cimport PyObject, PyTypeObject, newfunc
from cpython.unicode cimport PyUnicode_DATA, PyUnicode_GET_LENGTH, PyUnicode_KIND
from libc.stdint cimport uint32_t, uint64_t
from typing import Any

import renpy

# These hash functions use FNV-1a over Unicode code points. Their outputs are
# persisted in .rpyc and persistent files, so the algorithm and coercion semantics
# must remain identical across implementations.
#
# Rust is opt-in at build time. Ordinary Ren'Py builds keep the Cython implementation
# below; Rust-enabled librenpy builds define RENPY_RUSTYREN and link the matching
# no_std object into the archive.

cdef extern from *:
    """
    #include <stdint.h>

    #ifdef RENPY_RUSTYREN
    extern uint32_t rustyren_hash32(const void *data, Py_ssize_t length, int kind);
    extern uint64_t rustyren_hash64(const void *data, Py_ssize_t length, int kind);
    extern int rustyren_fix_locations(PyObject *node, PyObject *iter_child_nodes, Py_ssize_t line_delta, Py_ssize_t first_line_col_delta, Py_ssize_t rest_line_col_delta);
    static int rustyren_hash_enabled(void) { return 1; }
    #else
    static uint32_t rustyren_hash32(const void *data, Py_ssize_t length, int kind)
    {
        (void)data; (void)length; (void)kind;
        return 0;
    }
    static uint64_t rustyren_hash64(const void *data, Py_ssize_t length, int kind)
    {
        (void)data; (void)length; (void)kind;
        return 0;
    }
    static int rustyren_fix_locations(PyObject *node, PyObject *iter_child_nodes, Py_ssize_t line_delta, Py_ssize_t first_line_col_delta, Py_ssize_t rest_line_col_delta)
    {
        (void)node; (void)iter_child_nodes; (void)line_delta;
        (void)first_line_col_delta; (void)rest_line_col_delta;
        return 0;
    }
    static int rustyren_hash_enabled(void) { return 0; }
    #endif
    """
    int rustyren_hash_enabled()
    uint32_t rustyren_hash32(const void *data, Py_ssize_t length, int kind)
    uint64_t rustyren_hash64(const void *data, Py_ssize_t length, int kind)
    int rustyren_fix_locations(PyObject *node, PyObject *iter_child_nodes, Py_ssize_t line_delta, Py_ssize_t first_line_col_delta, Py_ssize_t rest_line_col_delta) except -1


# These private entry points expose the original Cython loops for parity tests
# and apples-to-apples benchmarks. Production callers should use hash32/hash64.
cpdef unsigned int _hash32_cython(s):
    if type(s) is not str:
        s = str(s)

    cdef str us = <str> s
    cdef unsigned int rv = 0x811c9dc5
    cdef Py_UCS4 u

    for u in us:
        rv ^= <unsigned int> u
        rv *= <unsigned int> 0x01000193

    return rv


cpdef unsigned long long _hash64_cython(s):
    if type(s) is not str:
        s = str(s)

    cdef str us = <str> s
    cdef unsigned long long rv = 0xcbf29ce484222325
    cdef Py_UCS4 u

    for u in us:
        rv ^= <unsigned int> u
        rv *= <unsigned long long> 0x100000001b3

    return rv


cpdef bint _rust_hash_backend_enabled():
    return rustyren_hash_enabled()


cpdef bint _rust_fix_locations(
    node,
    iter_child_nodes,
    Py_ssize_t line_delta,
    Py_ssize_t first_line_col_delta,
    Py_ssize_t rest_line_col_delta,
):
    if not rustyren_hash_enabled():
        return False

    rustyren_fix_locations(
        <PyObject *> node,
        <PyObject *> iter_child_nodes,
        line_delta,
        first_line_col_delta,
        rest_line_col_delta,
    )

    return True


cpdef unsigned int hash32(s):

    if type(s) is not str:
        s = str(s)

    cdef str us = <str> s

    if rustyren_hash_enabled():
        return rustyren_hash32(PyUnicode_DATA(us), PyUnicode_GET_LENGTH(us), PyUnicode_KIND(us))

    cdef unsigned int rv = 0x811c9dc5
    cdef Py_UCS4 u

    for u in us:
        rv ^= <unsigned int> u
        rv *= <unsigned int> 0x01000193

    return rv


cpdef unsigned long long hash64(s):

    if type(s) is not str:
        s = str(s)

    cdef str us = <str> s

    if rustyren_hash_enabled():
        return rustyren_hash64(PyUnicode_DATA(us), PyUnicode_GET_LENGTH(us), PyUnicode_KIND(us))

    cdef unsigned long long rv = 0xcbf29ce484222325
    cdef Py_UCS4 u

    for u in us:
        rv ^= <unsigned int> u
        rv *= <unsigned long long> 0x100000001b3

    return rv

PY_STRICT = 0x80
"""
A flag in PyExpr.py, set when a syntax error in the expression should be reported when the script loads, rather
than when the expression is evaluated. The low bits hold the python version.
"""


@cython.no_gc
cdef class PyExpr(str):
    """
    Represents a string containing python expression.
    """

    cdef public str filename
    cdef public unsigned int hashcode
    cdef public unsigned int linenumber
    cdef public unsigned short column

    # The python version the expression is written in, combined with PY_STRICT. PyExprs created before PY_STRICT
    # existed don't have it set, so they're not strict.
    cdef public unsigned char py

    @property
    def strict(self) -> bool:
        """
        True if a syntax error in this expression is reported when the script loads. Otherwise, it's reported
        when the expression is evaluated.
        """

        return bool(self.py & PY_STRICT)

    def __reduce__(self):
        return (PyExpr, (str(self), self.filename, self.linenumber, self.py, self.hashcode, self.column))


# cdef classes can't have a new method, so we have to modify the type to add our own.

cdef PyTypeObject *PyExprType = <PyTypeObject *> PyExpr
cdef newfunc old_pyexpr_newfunc = PyExprType.tp_new


cdef object PyExpr_new(type cls, PyObject *args, PyObject *kwargs):

    if not args:
        raise Exception("PyExpr.__new__ called incorrectly.")

    cdef tuple cargs = <tuple> args

    if len(cargs) == 6:
        s, filename, linenumber, py, hashcode, column = cargs
    elif len(cargs) == 5:
        s, filename, linenumber, py, hashcode = cargs
        column = 0
    elif len(cargs) == 4:
        s, filename, linenumber, py = cargs
        hashcode = None
        column = 0
    elif len(cargs) == 3:
        s, filename, linenumber = cargs
        py = 2
        hashcode = None
        column = 0
    else:
        raise Exception("PyExpr.__new__ called with invalid arguments.", str(<object> args))

    new_args = (s, )

    cdef PyExpr rv = old_pyexpr_newfunc(cls, <PyObject *> new_args, kwargs)

    if (py & ~PY_STRICT) != 3 and (py & ~PY_STRICT) != 2:
        raise ValueError("PyExpr was given an invalid value for its py argument. Did you put the column in the py argument?")

    if <PyObject *> rv:

        rv.filename = filename
        rv.linenumber = linenumber
        rv.column = column
        rv.py = py

        if hashcode is not None:
            rv.hashcode = hashcode
        else:
            rv.hashcode = hash32(s)

    return rv

PyExprType.tp_new = <newfunc> PyExpr_new


def make_pyexpr(s, str filename, int linenumber, int column, str text, int pos, bint strict=False):
    """
    Used by lexer to make a pyexpr, rapidly adjusting line number and column.

    `s`
        The string that is the expression.

    `filename`
        The name of the file the expression is in.

    `linenumber`
        The line number the logical line starts at.

    `column`
        The column the logical line starts at.

    `text`
        The text of the line.

    `pos`
        The position in the text where the expression starts.

    `strict`
        If true, the expression is marked with PY_STRICT.
    """

    cdef Py_UCS4 c
    cdef int i = 0

    for c in text:
        if i >= pos:
            break

        i += 1

        if c == 10: # NL
            linenumber += 1
            column = 0
        else:
            column += 1

    return PyExpr(s, filename, linenumber, (3 | PY_STRICT) if strict else 3, hash32(s), column)
