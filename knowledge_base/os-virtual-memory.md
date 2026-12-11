# Technical scope

Virtual addresses are translated to physical locations through page tables. A translation lookaside buffer caches recent translations. A page fault transfers control to the operating system so it can handle a missing mapping or invalid access.
