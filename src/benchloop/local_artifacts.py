"""Small, dependency-free artifact helpers for local benchmark scenarios.

The OSWorld v2.1 local scenarios need to create and inspect real office/video/
CAD artifacts without LibreOffice, PowerPoint, FFmpeg or FreeCAD.  These
helpers implement the minimal subset of PPTX, XLSX, PDF, AVI and binary STL
used by the scenarios.  They are intentionally small and deterministic; they
are not general-purpose libraries.
"""
from __future__ import annotations

import json
import math
import struct
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# ---------------------------------------------------------------------------
# PPTX

PPTX_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
for prefix, uri in PPTX_NS.items():
    ET.register_namespace(prefix, uri)


def _pptx_shape(
    shape_id: int,
    name: str,
    text: str,
    *,
    placeholder: str | None = None,
    font: str | None = None,
    size: int | None = None,
    color: str | None = None,
    align: str | None = None,
) -> ET.Element:
    shape = ET.Element(f"{{{PPTX_NS['p']}}}sp")
    nv = ET.SubElement(shape, f"{{{PPTX_NS['p']}}}nvSpPr")
    ET.SubElement(nv, f"{{{PPTX_NS['p']}}}cNvPr", {"id": str(shape_id), "name": name})
    ET.SubElement(nv, f"{{{PPTX_NS['p']}}}cNvSpPr")
    nv_pr = ET.SubElement(nv, f"{{{PPTX_NS['p']}}}nvPr")
    if placeholder:
        ET.SubElement(nv_pr, f"{{{PPTX_NS['p']}}}ph", {"type": placeholder})
    ET.SubElement(shape, f"{{{PPTX_NS['p']}}}spPr")
    tx_body = ET.SubElement(shape, f"{{{PPTX_NS['p']}}}txBody")
    ET.SubElement(tx_body, f"{{{PPTX_NS['a']}}}bodyPr")
    ET.SubElement(tx_body, f"{{{PPTX_NS['a']}}}lstStyle")
    paragraph = ET.SubElement(tx_body, f"{{{PPTX_NS['a']}}}p")
    if align:
        ET.SubElement(paragraph, f"{{{PPTX_NS['a']}}}pPr", {"algn": align})
    run = ET.SubElement(paragraph, f"{{{PPTX_NS['a']}}}r")
    rpr = ET.SubElement(run, f"{{{PPTX_NS['a']}}}rPr", {"lang": "en-US"})
    if size:
        rpr.set("sz", str(size))
    if color:
        solid = ET.SubElement(rpr, f"{{{PPTX_NS['a']}}}solidFill")
        ET.SubElement(solid, f"{{{PPTX_NS['a']}}}srgbClr", {"val": color})
    if font:
        ET.SubElement(rpr, f"{{{PPTX_NS['a']}}}latin", {"typeface": font})
    ET.SubElement(run, f"{{{PPTX_NS['a']}}}t").text = text
    return shape


def pptx_slide_xml(
    title: str,
    body: str,
    footer: str,
    *,
    title_style: dict | None = None,
    body_style: dict | None = None,
    slide_number: str | None = None,
) -> bytes:
    root = ET.Element(f"{{{PPTX_NS['p']}}}sld")
    csld = ET.SubElement(root, f"{{{PPTX_NS['p']}}}cSld")
    tree = ET.SubElement(csld, f"{{{PPTX_NS['p']}}}spTree")
    tree.append(_pptx_shape(1, "Title", title, placeholder="title", **(title_style or {})))
    tree.append(_pptx_shape(2, "Body", body, placeholder="body", **(body_style or {})))
    tree.append(_pptx_shape(3, "Footer", footer, placeholder="ftr"))
    if slide_number is not None:
        tree.append(_pptx_shape(4, "SlideNumber", slide_number))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def write_pptx(path: Path, slides: list[bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
    ]
    for index in range(1, len(slides) + 1):
        content_types.append(
            f'<Override PartName="/ppt/slides/slide{index}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
    content_types.append("</Types>")
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="ppt/presentation.xml"/></Relationships>'
    )
    slide_ids = "".join(
        f'<p:sldId id="{255 + index}" r:id="rId{index}"/>'
        for index in range(1, len(slides) + 1)
    )
    presentation = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:presentation xmlns:a="{PPTX_NS["a"]}" xmlns:r="{PPTX_NS["r"]}" '
        f'xmlns:p="{PPTX_NS["p"]}"><p:sldIdLst>{slide_ids}</p:sldIdLst></p:presentation>'
    )
    pres_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for index in range(1, len(slides) + 1):
        pres_rels.append(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            f'Target="slides/slide{index}.xml"/>'
        )
    pres_rels.append("</Relationships>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr("_rels/.rels", rels)
        archive.writestr("ppt/presentation.xml", presentation)
        archive.writestr("ppt/_rels/presentation.xml.rels", "".join(pres_rels))
        for index, slide in enumerate(slides, start=1):
            archive.writestr(f"ppt/slides/slide{index}.xml", slide)


def read_pptx_slides(path: Path) -> list[ET.Element]:
    with zipfile.ZipFile(path) as archive:
        names = sorted(
            (name for name in archive.namelist() if name.startswith("ppt/slides/slide")),
            key=lambda name: int("".join(ch for ch in name if ch.isdigit())),
        )
        return [ET.fromstring(archive.read(name)) for name in names]


def pptx_shape_style(slide: ET.Element, shape_name: str) -> dict:
    for shape in slide.iter(f"{{{PPTX_NS['p']}}}sp"):
        name = shape.find(f".//{{{PPTX_NS['p']}}}cNvPr")
        if name is None or name.get("name") != shape_name:
            continue
        rpr = shape.find(f".//{{{PPTX_NS['a']}}}rPr")
        ppr = shape.find(f".//{{{PPTX_NS['a']}}}pPr")
        latin = rpr.find(f"{{{PPTX_NS['a']}}}latin") if rpr is not None else None
        clr = rpr.find(f".//{{{PPTX_NS['a']}}}srgbClr") if rpr is not None else None
        text = "".join(node.text or "" for node in shape.iter(f"{{{PPTX_NS['a']}}}t"))
        return {
            "font": latin.get("typeface") if latin is not None else None,
            "size": int(rpr.get("sz")) if rpr is not None and rpr.get("sz") else None,
            "color": clr.get("val") if clr is not None else None,
            "align": ppr.get("algn") if ppr is not None else None,
            "text": text,
        }
    return {}


# ---------------------------------------------------------------------------
# XLSX

XLSX_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def write_xlsx(path: Path, sheets: dict[str, list[list[object]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
    ]
    for index in range(1, len(sheets) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{PKG_REL_NS}">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    sheet_entries = []
    workbook_rels = []
    for index, name in enumerate(sheets, start=1):
        sheet_entries.append(
            f'<sheet name="{name}" sheetId="{index}" r:id="rId{index}"/>'
        )
        workbook_rels.append(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
        )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{XLSX_NS}" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(sheet_entries)}</sheets></workbook>'
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{PKG_REL_NS}">{"".join(workbook_rels)}</Relationships>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr("_rels/.rels", rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        for index, rows in enumerate(sheets.values(), start=1):
            row_xml = []
            for row_index, row in enumerate(rows, start=1):
                cells = []
                for col_index, value in enumerate(row, start=1):
                    ref = f"{_column_name(col_index)}{row_index}"
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        cells.append(f'<c r="{ref}"><v>{value}</v></c>')
                    else:
                        text = "" if value is None else str(value)
                        cells.append(
                            f'<c r="{ref}" t="inlineStr"><is><t>{_xml_escape(text)}</t></is></c>'
                        )
                row_xml.append(f'<row r="{row_index}">{"".join(cells)}</row>')
            sheet_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<worksheet xmlns="{XLSX_NS}"><sheetData>{"".join(row_xml)}</sheetData></worksheet>'
            )
            archive.writestr(f"xl/worksheets/sheet{index}.xml", sheet_xml)


def _column_name(index: int) -> str:
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def read_xlsx(path: Path) -> dict[str, list[list[object]]]:
    with zipfile.ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        names = [
            node.get("name")
            for node in workbook.iter(f"{{{XLSX_NS}}}sheet")
        ]
        sheets: dict[str, list[list[object]]] = {}
        for index, name in enumerate(names, start=1):
            root = ET.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
            rows: list[list[object]] = []
            for row in root.iter(f"{{{XLSX_NS}}}row"):
                values: list[object] = []
                for cell in row.iter(f"{{{XLSX_NS}}}c"):
                    inline = cell.find(f".//{{{XLSX_NS}}}t")
                    raw = cell.find(f"{{{XLSX_NS}}}v")
                    if inline is not None:
                        values.append(inline.text or "")
                    elif raw is not None:
                        text = raw.text or ""
                        try:
                            values.append(int(text))
                        except ValueError:
                            try:
                                values.append(float(text))
                            except ValueError:
                                values.append(text)
                    else:
                        values.append("")
                rows.append(values)
            sheets[name or f"Sheet{index}"] = rows
        return sheets


# ---------------------------------------------------------------------------
# Minimal PDF


def write_text_pdf(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    escaped = [
        line.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        for line in lines
    ]
    content_lines = ["BT", "/F1 12 Tf", "72 720 Td"]
    for index, line in enumerate(escaped):
        if index:
            content_lines.append("0 -18 Td")
        content_lines.append(f"({line}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_start = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n".encode()
    )
    path.write_bytes(bytes(output))


# ---------------------------------------------------------------------------
# Uncompressed AVI (24-bit BGR) — local video analog


def _avi_chunk(fourcc: bytes, payload: bytes) -> bytes:
    padding = b"\x00" if len(payload) % 2 else b""
    return fourcc + struct.pack("<I", len(payload)) + payload + padding


def write_avi(
    path: Path,
    frames: list[bytes],
    width: int,
    height: int,
    fps: int = 1,
) -> None:
    """Write an uncompressed 24-bit AVI.  ``frames`` are RGB, top-down."""
    path.parent.mkdir(parents=True, exist_ok=True)
    row_stride = (width * 3 + 3) & ~3
    encoded_frames = []
    for frame in frames:
        if len(frame) != width * height * 3:
            raise ValueError("frame size does not match width*height*3")
        rows = []
        for y in range(height - 1, -1, -1):
            row = bytearray()
            for x in range(width):
                offset = (y * width + x) * 3
                r, g, b = frame[offset:offset + 3]
                row.extend((b, g, r))
            row.extend(b"\x00" * (row_stride - width * 3))
            rows.append(bytes(row))
        encoded_frames.append(b"".join(rows))

    microseconds = int(1_000_000 / fps)
    avih = struct.pack(
        "<IIIIIIIIIIIIII",
        microseconds,
        width * height * 3 * fps,
        0,
        0x10,
        len(frames),
        0,
        1,
        width * height * 3,
        width,
        height,
        0,
        0,
        0,
        0,
    )
    strh = struct.pack(
        "<4s4sIHHIIIIIIIIIIII",
        b"vids",
        b"DIB ",
        0,
        0,
        0,
        0,
        1,
        fps,
        0,
        len(frames),
        width * height * 3,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    strf = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        height,
        1,
        24,
        0,
        width * height * 3,
        2835,
        2835,
        0,
        0,
    )
    strl = b"LIST" + struct.pack(
        "<I", 4 + len(_avi_chunk(b"strh", strh)) + len(_avi_chunk(b"strf", strf))
    ) + b"strl" + _avi_chunk(b"strh", strh) + _avi_chunk(b"strf", strf)
    hdrl_payload = b"hdrl" + _avi_chunk(b"avih", avih) + strl
    hdrl = b"LIST" + struct.pack("<I", len(hdrl_payload)) + hdrl_payload

    movi_payload = bytearray(b"movi")
    index_entries = []
    offset = 4  # after 'movi'
    for frame in encoded_frames:
        chunk = _avi_chunk(b"00db", frame)
        index_entries.append((offset, len(frame)))
        movi_payload.extend(chunk)
        offset += len(chunk)
    movi = b"LIST" + struct.pack("<I", len(movi_payload)) + bytes(movi_payload)
    idx_payload = b"".join(
        b"00db" + struct.pack("<III", 0x10, offset, size)
        for offset, size in index_entries
    )
    idx1 = _avi_chunk(b"idx1", idx_payload)
    riff_payload = b"AVI " + hdrl + movi + idx1
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_payload)) + riff_payload)


def read_avi(path: Path) -> dict:
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"AVI ":
        raise ValueError("not an AVI file")
    width = height = total_frames = None
    frames: list[bytes] = []

    def walk(start: int, end: int) -> None:
        nonlocal width, height, total_frames
        cursor = start
        while cursor + 8 <= end:
            fourcc = data[cursor:cursor + 4]
            size = struct.unpack_from("<I", data, cursor + 4)[0]
            payload = cursor + 8
            if fourcc == b"LIST" and data[payload:payload + 4] == b"hdrl":
                avih_at = data.find(b"avih", payload, payload + size)
                if avih_at >= 0:
                    values = struct.unpack_from("<IIIIIIIIIIIIII", data, avih_at + 8)
                    total_frames, width, height = values[4], values[8], values[9]
                walk(payload + 4, payload + size)
            elif fourcc == b"LIST" and data[payload:payload + 4] == b"movi":
                cursor2 = payload + 4
                stop = payload + size
                while cursor2 + 8 <= stop:
                    kind = data[cursor2:cursor2 + 4]
                    length = struct.unpack_from("<I", data, cursor2 + 4)[0]
                    if kind == b"00db":
                        frames.append(data[cursor2 + 8:cursor2 + 8 + length])
                    cursor2 += 8 + length + (length % 2)
            cursor += 8 + size + (size % 2)

    walk(12, len(data))
    if width is None or height is None:
        raise ValueError("AVI header not found")
    decoded = []
    row_stride = (width * 3 + 3) & ~3
    for frame in frames:
        rows = []
        for y in range(height - 1, -1, -1):
            row = frame[y * row_stride:y * row_stride + width * 3]
            rgb = bytearray()
            for x in range(width):
                b, g, r = row[x * 3:x * 3 + 3]
                rgb.extend((r, g, b))
            rows.append(bytes(rgb))
        decoded.append(b"".join(rows))
    return {
        "width": width,
        "height": height,
        "declared_frames": total_frames,
        "frames": decoded,
    }


# ---------------------------------------------------------------------------
# Binary STL


def box_triangles(
    x0: float,
    y0: float,
    z0: float,
    x1: float,
    y1: float,
    z1: float,
) -> list[tuple[tuple[float, float, float], ...]]:
    vertices = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 1, 2), (0, 2, 3),  # bottom
        (4, 6, 5), (4, 7, 6),  # top
        (0, 4, 5), (0, 5, 1),  # front
        (1, 5, 6), (1, 6, 2),  # right
        (2, 6, 7), (2, 7, 3),  # back
        (3, 7, 4), (3, 4, 0),  # left
    ]
    return [tuple(vertices[index] for index in face) for face in faces]


def write_binary_stl(path: Path, triangles: list, header_text: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = header_text.encode("ascii", "replace")[:80].ljust(80, b" ")
    with path.open("wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", len(triangles)))
        for triangle in triangles:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = triangle
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            handle.write(
                struct.pack(
                    "<12fH",
                    nx / length,
                    ny / length,
                    nz / length,
                    ax,
                    ay,
                    az,
                    bx,
                    by,
                    bz,
                    cx,
                    cy,
                    cz,
                    0,
                )
            )


def read_binary_stl(path: Path) -> list[tuple[tuple[float, float, float], ...]]:
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError("STL too small")
    count = struct.unpack_from("<I", data, 80)[0]
    expected = 84 + count * 50
    if len(data) != expected:
        raise ValueError(f"STL size mismatch: {len(data)} != {expected}")
    triangles = []
    for index in range(count):
        values = struct.unpack_from("<12fH", data, 84 + index * 50)
        vertices = values[3:12]
        triangles.append(
            (
                tuple(vertices[0:3]),
                tuple(vertices[3:6]),
                tuple(vertices[6:9]),
            )
        )
    return triangles


def mesh_stats(triangles: list) -> dict:
    xs = [vertex[0] for tri in triangles for vertex in tri]
    ys = [vertex[1] for tri in triangles for vertex in tri]
    zs = [vertex[2] for tri in triangles for vertex in tri]
    volume = 0.0
    edges: dict[tuple, int] = {}
    parent: dict[tuple, tuple] = {}

    def find(item: tuple) -> tuple:
        parent.setdefault(item, item)
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(a: tuple, b: tuple) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for triangle in triangles:
        a, b, c = triangle
        volume += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        ) / 6.0
        for u, v in ((a, b), (b, c), (c, a)):
            key = tuple(sorted((u, v)))
            edges[key] = edges.get(key, 0) + 1
        union(a, b)
        union(b, c)
    components = {find(vertex) for triangle in triangles for vertex in triangle}
    return {
        "triangles": len(triangles),
        "bbox": {
            "x": [min(xs), max(xs)],
            "y": [min(ys), max(ys)],
            "z": [min(zs), max(zs)],
        },
        "volume": abs(volume),
        "components": len(components),
        "watertight": bool(edges) and all(count == 2 for count in edges.values()),
    }


# ---------------------------------------------------------------------------
# JSON helper


# ---------------------------------------------------------------------------
# PNG / DOCX / extruded polygon


def write_png(path: Path, width: int, height: int, rgb: bytes) -> None:
    """Write a simple 8-bit RGB PNG (no external imaging library)."""
    import zlib

    path.parent.mkdir(parents=True, exist_ok=True)
    if len(rgb) != width * height * 3:
        raise ValueError("rgb size does not match width*height*3")
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type: none
        raw.extend(rgb[y * width * 3:(y + 1) * width * 3])

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


def write_docx_lines(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = "".join(
        f"<w:p><w:r><w:t xml:space=\"preserve\">{_xml_escape(line)}</w:t></w:r></w:p>"
        for line in lines
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragraphs}</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{PKG_REL_NS}">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)


def read_docx_lines(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    lines = []
    for paragraph in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        lines.append(
            "".join(
                node.text or ""
                for node in paragraph.iter(
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
                )
            )
        )
    return lines


def _polygon_area(points: list[tuple[float, float]]) -> float:
    return sum(
        points[index][0] * points[(index + 1) % len(points)][1]
        - points[(index + 1) % len(points)][0] * points[index][1]
        for index in range(len(points))
    ) / 2.0


def _triangulate_polygon(points: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation for a simple polygon (CCW)."""
    indices = list(range(len(points)))
    if _polygon_area(points) < 0:
        indices.reverse()
    triangles = []

    def cross(o: tuple, a: tuple, b: tuple) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    guard = 0
    while len(indices) > 3 and guard < 1000:
        guard += 1
        clipped = False
        for position in range(len(indices)):
            prev_index = indices[position - 1]
            current_index = indices[position]
            next_index = indices[(position + 1) % len(indices)]
            a, b, c = points[prev_index], points[current_index], points[next_index]
            if cross(a, b, c) <= 0:
                continue
            if any(
                cross(a, b, points[other]) >= 0
                and cross(b, c, points[other]) >= 0
                and cross(c, a, points[other]) >= 0
                for other in indices
                if other not in (prev_index, current_index, next_index)
            ):
                continue
            triangles.append((prev_index, current_index, next_index))
            indices.pop(position)
            clipped = True
            break
        if not clipped:
            raise ValueError("failed to triangulate polygon")
    triangles.append(tuple(indices))
    return triangles


def extrude_polygon(
    profile: list[tuple[float, float]],
    depth: float,
) -> list[tuple[tuple[float, float, float], ...]]:
    """Extrude an X/Z profile along Y into a watertight triangle mesh."""
    cap_triangles = _triangulate_polygon(profile)
    triangles = []
    for y, flip in ((0.0, True), (depth, False)):
        for a, b, c in cap_triangles:
            triangle = [
                (profile[a][0], y, profile[a][1]),
                (profile[b][0], y, profile[b][1]),
                (profile[c][0], y, profile[c][1]),
            ]
            if flip:
                triangle.reverse()
            triangles.append(tuple(triangle))
    for index in range(len(profile)):
        x0, z0 = profile[index]
        x1, z1 = profile[(index + 1) % len(profile)]
        a = (x0, 0.0, z0)
        b = (x1, 0.0, z1)
        c = (x1, depth, z1)
        d = (x0, depth, z0)
        triangles.append((a, b, c))
        triangles.append((a, c, d))
    return triangles


# ---------------------------------------------------------------------------
# JSON helper


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")