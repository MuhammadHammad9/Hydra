"""The projector stream over a slow link (D-067)."""

import asyncio
import json
import zlib


async def source(items):
    for item in items:
        yield item


async def collect(frames):
    return [f async for f in frames]


def test_d_067_each_frame_can_be_read_at_once_and_is_much_smaller(mod, make_board):
    b = make_board()
    snaps = [b.encode(b.build_snapshot(1000.0 + i / 4)) for i in range(40)]
    packed = asyncio.run(collect(mod.gzip_frames(source(snaps))))
    reader = zlib.decompressobj(31)
    for plain, chunk in zip(snaps, packed, strict=True):
        assert reader.decompress(chunk) == plain  # nothing waits for a later frame
    assert sum(map(len, packed)) * 4 < sum(map(len, snaps))


def test_d_067_slow_stream_keeps_the_first_and_every_fourth_snapshot(mod):
    frames = [b"retry: 2000\n\n", *(b"data: %d\n\n" % i for i in range(9)), b": keep-alive\n\n"]
    got = asyncio.run(collect(mod.every_nth(source(frames), 4)))
    assert got[1:-1] == [b"data: 0\n\n", b"data: 4\n\n", b"data: 8\n\n"]
    assert got[0] == frames[0] and got[-1] == frames[-1]
    assert json.loads(got[1][5:]) == 0
