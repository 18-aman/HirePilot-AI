# Technical scope

A fake client can make the first request appear to time out and the second appear to succeed. Use this to test whether the caller attempts a retry. The fake does not model server persistence or duplicate writes.
