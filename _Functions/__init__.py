"""_Functions package - no import-time side effects.

TazUO's scripting engine injects the real game API object into the Python
builtins of every script (ScriptFile.cs:
    PythonEngine.GetBuiltinModule().SetVariable("API", api))
so bare `API.` references work in every module without any import.

Do NOT add `import API` to files that are imported by other scripts: the
engine only strips that line from the *entry* script, and executing the
generated API.py stub raises NameError (it exists for IDE autocomplete only).
"""
