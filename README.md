# mdoc-decoder

**Python decoder for ISO/IEC 18013-5 mDL (`mdoc:`) strings**

This tool decodes mobile driver’s license (mDL) QR code payloads, such as those issued by the California DMV, supporting multiple encodings, compression, and signed CBOR payloads.

---

## Features

- Base45 and Base64URL  
- Handles zlib-compressed payloads  
- Parses `COSE_Sign1` and extracts the signed payload  
- Recursively decodes CBOR semantic tags, including embedded CBOR (tag 24)  
- Converts binary blobs to Base64 strings and dict keys to strings  

---

## Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/yourusername/mdoc-decoder.git
cd mdoc-decoder
pip install base45 cbor2 pycose
```

---

## Usage

### Command-Line
`python decode_mdoc.py "mdoc:owBjMS4wAY..."`

or, if the prefix is removed:
`python decode_mdoc.py "owBjMS4wAY..."`

### Example Output
```
{
  "is_cose_signed": true,
  "cbor": {
    "firstName": "John",
    "lastName": "Doe",
    "dateOfBirth": "1990-01-01",
    "documentNumber": "D1234567"
  },
  "meta": {
    "compressed": true,
    "encoding_tried": "base45",
    "has_cose": true
  }
}
```

## Notes
- Many mDL QR payloads are zlib-compressed, and this decoder handles both compressed and uncompressed payloads.
- If pycose is not installed, COSE signature parsing will be skipped.
- Embedded CBOR tags (tag 24) are recursively decoded for full JSON compatibility.