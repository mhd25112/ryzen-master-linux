/* Native, non-privileged host for the embedded Linux Ryzen Master modules.
 * Application bytecode is frozen at build time. No shell or external Python
 * process is started. Qt is shared from the private application directory.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <limits.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>
#include "frozen.h"

static int fail(const char *reason)
{
    fprintf(stderr, "Ryzen Master: %s\n", reason);
    if (Py_IsInitialized() && PyErr_Occurred()) PyErr_Print();
    return 1;
}

int main(int argc, char **argv)
{
    if (getuid() == 0 || geteuid() != getuid())
        return fail("Run as a normal desktop user.");
    char root[PATH_MAX], runtime[PATH_MAX];
    ssize_t n = readlink("/proc/self/exe", root, sizeof root - 1);
    if (n <= 0 || n == sizeof root - 1) return fail("Cannot locate binary.");
    root[n] = '\0';
    char *p = strrchr(root, '/');
    if (!p) return fail("Invalid binary path.");
    *p = 0;
    p = strrchr(root, '/');
    if (!p) return fail("Invalid installation.");
    *p = 0;
    if (snprintf(runtime, sizeof runtime, "%s/lib/ryzen-master/python", root) >= (int)sizeof runtime)
        return fail("Private library path too long.");
    PyImport_FrozenModules = modules;
    PyPreConfig pre;
    PyPreConfig_InitIsolatedConfig(&pre);
    pre.utf8_mode = 1;
    pre.configure_locale = 1;
    PyStatus init = Py_PreInitialize(&pre);
    if (PyStatus_Exception(init)) Py_ExitStatusException(init);
    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.parse_argv = 0;
    config.site_import = 0;
    config.write_bytecode = 0;
    config.install_signal_handlers = 1;
    config.use_frozen_modules = 1;
    PyStatus status = PyConfig_SetString(&config, &config.home, L"/usr");
    if (!PyStatus_Exception(status)) status = PyConfig_SetBytesArgv(&config, argc, argv);
    if (!PyStatus_Exception(status)) status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) Py_ExitStatusException(status);
    PyObject *path = PyUnicode_DecodeFSDefault(runtime);
    if (!path || PyList_Insert(PySys_GetObject("path"), 0, path) < 0)
        return fail("Cannot locate Qt.");
    Py_DECREF(path);
    PyObject *app = PyImport_ImportModule("ryzen_master_app");
    if (!app) return fail("Cannot import the application.");
    PyObject *result = PyObject_CallMethod(app, "main", NULL);
    Py_DECREF(app);
    if (!result) return fail("Application failure.");
    long code = PyLong_AsLong(result);
    Py_DECREF(result);
    if (PyErr_Occurred()) return fail("Invalid exit status.");
    if (Py_FinalizeEx() < 0) return 120;
    return (int)code;
}
