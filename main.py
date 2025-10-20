#!/usr/bin/env python3
"""
decode_mdoc.py

Decoder for ISO/IEC 18013-5 "mdoc:" strings (e.g. California DMV mDL QR payloads).

Features:
- Supports Base45 and Base64URL encodings
- Handles zlib-compressed payloads
- Parses COSE_Sign1 if present and extracts its payload
- Recursively decodes CBOR semantic tags (including tag 24: embedded CBOR)
- Converts binary blobs to base64 strings for JSON serialization
- Converts map keys to strings so json.dumps() won't raise TypeError

Requires:
    pip install base45 cbor2 pycose

Usage:
    python decode_mdoc.py "mdoc:owBjMS4wAY..."
    or
    python decode_mdoc.py "oc..."      # if prefix removed
"""

import sys
import json
import base64
import zlib

import cbor2
import base45
from cbor2 import CBORTag

# pycose import may fail if not installed; handle gracefully.
try:
    from cose.messages import CoseMessage
except Exception:
    CoseMessage = None


def normalize(obj):
    """
    Recursively convert CBOR objects into JSON-serializable Python types.
    - dict keys are stringified
    - bytes -> base64 string
    - CBORTag:
        - tag 24 containing bytes -> decode inner CBOR and normalize
        - otherwise: {"_tag": <tag>, "value": <normalized value>}
    """
    # dict (maps)
    if isinstance(obj, dict):
        new = {}
        for k, v in obj.items():
            # stringify keys (they can be ints or bytes in CBOR)
            if isinstance(k, bytes):
                k_str = base64.b64encode(k).decode("utf-8")
            else:
                k_str = str(k)
            new[k_str] = normalize(v)
        return new

    # list / tuple
    if isinstance(obj, (list, tuple)):
        return [normalize(x) for x in obj]

    # bytes -> base64
    if isinstance(obj, (bytes, bytearray)):
        return base64.b64encode(bytes(obj)).decode("utf-8")

    # CBOR tag
    if isinstance(obj, CBORTag):
        # Tag 24: embedded CBOR (usually bytes containing CBOR)
        if obj.tag == 24:
            # If the value is bytes, attempt to cbor2.loads it
            val = obj.value
            if isinstance(val, (bytes, bytearray)):
                try:
                    inner = cbor2.loads(bytes(val))
                    return normalize(inner)
                except Exception:
                    # fallback to base64 if inner decode fails
                    return {"_tag": 24, "value": base64.b64encode(bytes(val)).decode("utf-8")}
            else:
                # value not bytes - just normalize it
                return {"_tag": 24, "value": normalize(val)}
        else:
            # Generic handling for other tags
            return {"_tag": obj.tag, "value": normalize(obj.value)}

    # primitive JSON-serializable types (int, float, str, bool, None)
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj

    # fallback: string representation
    return str(obj)


def decode_mdoc(mdoc_string: str):
    # Strip known prefixes
    for prefix in ("mdoc:", "DC1:"):
        if mdoc_string.startswith(prefix):
            mdoc_string = mdoc_string[len(prefix):]

    # Attempt Base45 first, then Base64URL
    data = None
    tried = []
    try:
        data = base45.b45decode(mdoc_string)
        tried.append("base45")
        print("[+] Detected Base45 encoding.")
    except Exception:
        tried.append("base45 failed")
        # Try Base64URL / base64 (normalize padding)
        try:
            padded = mdoc_string + "=" * (-len(mdoc_string) % 4)
            data = base64.urlsafe_b64decode(padded)
            tried.append("base64url")
            print("[+] Detected Base64URL encoding.")
        except Exception as e:
            tried.append("base64url failed")
            raise ValueError(f"Not Base45 or Base64URL encoded (attempts: {tried})") from e

    # Attempt zlib decompression (many MDOCs are compressed)
    decompressed = False
    try:
        decompressed_data = zlib.decompress(data)
        data = decompressed_data
        decompressed = True
        print("[+] Decompressed with zlib.")
    except Exception:
        # assume not compressed
        print("[*] Payload not zlib-compressed (or decompression failed) — continuing with raw bytes.")

    # Try to parse COSE_Sign1 (if pycose installed)
    cose_msg = None
    payload = data
    if CoseMessage is not None:
        try:
            cose_msg = CoseMessage.decode(data)
            # CoseMessage.payload contains the raw payload bytes (signed content)
            payload = cose_msg.payload
            print("[+] Parsed COSE_Sign1 structure; extracted payload.")
        except Exception:
            # Not a COSE message; proceed with raw CBOR payload
            cose_msg = None
            payload = data
            print("[!] Not COSE (or COSE parsing failed) — using raw CBOR payload.")
    else:
        print("[!] pycose not installed; skipping COSE parsing. To enable, pip install pycose")

    # Decode CBOR payload
    try:
        cbor_data = cbor2.loads(payload)
        print("[+] CBOR decoded successfully.")
    except Exception as e:
        # If CBOR decode fails, show helpful debug
        raise ValueError("Failed to decode CBOR payload. Payload may not be CBOR or is corrupted.") from e

    # Normalize into JSON-serializable structure
    normalized = normalize(cbor_data)

    return {
        "is_cose_signed": cose_msg is not None,
        "cbor": normalized,
        # include a little debug metadata
        "meta": {
            "compressed": decompressed,
            "encoding_tried": "base45" if "base45" in tried else "base64url",
            "has_cose": cose_msg is not None,
        }
    }


def main():
    if len(sys.argv) != 2:
        print("Usage: python decode_mdoc.py '<mdoc-string>'")
        sys.exit(1)

    mdoc_str = sys.argv[1]
    result = decode_mdoc(mdoc_str)

    # pretty-print JSON
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
