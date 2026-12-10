#include <stdint.h>

uint32_t rustyren_hash32(const void *data, intptr_t length, int kind);
uint64_t rustyren_hash64(const void *data, intptr_t length, int kind);

uint32_t rustyren_c_hash32(const void *data, intptr_t length, int kind)
{
    return rustyren_hash32(data, length, kind);
}

uint64_t rustyren_c_hash64(const void *data, intptr_t length, int kind)
{
    return rustyren_hash64(data, length, kind);
}

/*
 * The archive-link probes only exercise the hash ABI. The Rust object also
 * contains an AST helper that is linked against CPython in real extensions;
 * provide inert symbols here so this standalone C probe does not need Python.
 */
typedef struct _object PyObject;

PyObject *PyExc_AttributeError = 0;
PyObject *PyExc_TypeError = 0;
PyObject *PyExc_OverflowError = 0;

PyObject *PyObject_GetAttrString(PyObject *object, const char *name)
{
    (void)object;
    (void)name;
    return 0;
}

int PyObject_SetAttrString(PyObject *object, const char *name, PyObject *value)
{
    (void)object;
    (void)name;
    (void)value;
    return -1;
}

PyObject *PyObject_CallOneArg(PyObject *callable, PyObject *argument)
{
    (void)callable;
    (void)argument;
    return 0;
}

PyObject *PyIter_Next(PyObject *iterator)
{
    (void)iterator;
    return 0;
}

int PySequence_Contains(PyObject *sequence, PyObject *value)
{
    (void)sequence;
    (void)value;
    return -1;
}

intptr_t PyLong_AsSsize_t(PyObject *value)
{
    (void)value;
    return -1;
}

PyObject *PyLong_FromSsize_t(intptr_t value)
{
    (void)value;
    return 0;
}

PyObject *PyUnicode_FromString(const char *value)
{
    (void)value;
    return 0;
}

PyObject *PyErr_Occurred(void)
{
    return 0;
}

void PyErr_Clear(void)
{
}

int PyErr_ExceptionMatches(PyObject *exception)
{
    (void)exception;
    return 0;
}

void PyErr_SetString(PyObject *exception, const char *message)
{
    (void)exception;
    (void)message;
}

void Py_DecRef(PyObject *object)
{
    (void)object;
}

int Py_EnterRecursiveCall(const char *where)
{
    (void)where;
    return 0;
}

void Py_LeaveRecursiveCall(void)
{
}

