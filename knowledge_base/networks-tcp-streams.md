# Technical scope

TCP exposes an ordered byte stream with reliability mechanisms. It does not preserve application message boundaries, so applications must implement framing, for example with a length prefix. One receive can return part of a message or bytes spanning messages.
