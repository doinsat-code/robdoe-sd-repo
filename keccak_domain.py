def keccak256(data: bytes) -> bytes:
    # Keccak-256 sponge (rate = 1088 bits = 136 bytes, output = 32 bytes, suffix = 0x01)
    rate = 136
    state = [0] * 25
    rc = [
        0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
        0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
        0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
        0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
        0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
        0x8000000080008081, 0x0000000000008080, 0x0000000080000001, 0x8000000080008008,
    ]
    rot = [
        [0, 36, 3, 41, 18],
        [1, 44, 10, 45, 2],
        [62, 6, 43, 15, 61],
        [28, 55, 25, 21, 56],
        [27, 20, 39, 8, 14],
    ]
    mask = (1 << 64) - 1
    rol64 = lambda v, n: ((v << n) & mask) | (v >> (64 - n))

    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != (rate - 1):
        padded.append(0x00)
    padded.append(0x80)

    for offset in range(0, len(padded), rate):
        block = padded[offset:offset + rate]
        for i in range(17):
            lane = int.from_bytes(block[i * 8:(i + 1) * 8], "little")
            state[i] ^= lane

        for rnd in range(24):
            # theta
            c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
            d = [c[(x + 4) % 5] ^ rol64(c[(x + 1) % 5], 1) for x in range(5)]
            for i in range(25):
                state[i] ^= d[i % 5]

            # rho & pi
            b = [0] * 25
            for y in range(5):
                for x in range(5):
                    ny = (2 * x + 3 * y) % 5
                    b[ny * 5 + x] = rol64(state[y * 5 + x], rot[y][x])

            # chi
            for y in range(5):
                row = y * 5
                for x in range(5):
                    state[row + x] = b[row + x] ^ ((~b[row + ((x + 1) % 5)]) & b[row + ((x + 2) % 5)])

            # iota
            state[0] ^= rc[rnd]

    out = bytearray()
    for i in range(4):
        out.extend(state[i].to_bytes(8, "little"))
    return bytes(out)

domain = "aiagency101.xyo"
digest = keccak256(domain.encode("utf-8"))
hex_hash = "0x" + digest.hex()
token_id = int.from_bytes(digest, "big")

print(f"Domain:      {domain}")
print(f"keccak256:   {hex_hash}")
print(f"uint256 ID:  {token_id}")
