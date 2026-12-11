# Technical scope

Default argument objects are created when Python executes the function definition. A list default therefore survives later calls, and appending mutates the shared object. A None sentinel lets the function allocate a fresh list only when the caller omits it.
