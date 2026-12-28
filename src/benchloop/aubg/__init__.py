"""AUBG's wire as its public documents say (docs/api.md, client v0.1.5): a mock server on this machine and an adapter for our player.

``rules``   what a session accepts and refuses, and the messages, as plain data
``games``   the two kinds of game as state machines without a socket and with a clock that is handed in
``ws``      WebSocket frames (RFC 6455) with the standard library
``mock``    the HTTP and WebSocket server over the games, only on this machine
``worlds``  what is played on: our own island through the runtime of louis-vision, or a tiny made-up one for tests
``adapter`` a player on either track; it refuses every address that is not this machine

Nothing here speaks to the official server, and no score that comes out of it is AUBG's.
"""
