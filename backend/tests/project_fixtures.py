"""Small real files of many fields, built in memory: what candidates submit.

`SAMPLES` holds one file for every readable format in `formats.FORMATS`, so a
format added to the table without a sample fails `test_project_reading`.
"""
from __future__ import annotations

import io
import json
import struct
import zipfile


def zip_bytes(entries: dict[str, bytes | str], *, comment: bytes = b"") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.comment = comment
    return buffer.getvalue()


def docx_bytes() -> bytes:
    import docx

    document = docx.Document()
    document.add_heading("Dissolution method validation", level=1)
    document.add_paragraph(
        "The dissolution method was validated for linearity, accuracy and precision."
    )
    document.add_heading("Stability results", level=2)
    document.add_paragraph("Samples were stored at controlled temperature and tested each month.")
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def pdf_bytes(text: str = "Bridge deck load calculation for a simply supported span") -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % xref


_X = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def xlsx_bytes() -> bytes:
    return zip_bytes({
        "[Content_Types].xml": "<Types/>",
        "xl/workbook.xml": f'<workbook {_X} xmlns:r="{_R}"><sheets>'
        '<sheet name="Cash flow" sheetId="1" r:id="rId1"/>'
        '<sheet name="Assumptions" sheetId="2" r:id="rId2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/'
        'package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml"/></Relationships>',
        "xl/sharedStrings.xml": f"<sst {_X}><si><t>Year</t></si><si><t>Net cash</t></si></sst>",
        "xl/worksheets/sheet1.xml": f'<worksheet {_X}><sheetData><row r="1">'
        '<c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row><row r="2">'
        '<c r="A2"><v>1</v></c><c r="B2"><f>NPV(0.1,B3:B9)+IRR(B3:B9)</f><v>12</v></c></row>'
        "</sheetData></worksheet>",
        "xl/worksheets/sheet2.xml": f'<worksheet {_X}><sheetData><row r="1">'
        '<c r="A1" t="inlineStr"><is><t>Growth rate</t></is></c>'
        '<c r="B1" t="inlineStr"><is><t>Discount rate</t></is></c></row></sheetData></worksheet>',
    })


def pptx_bytes() -> bytes:
    a = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'

    def slide(*lines: str) -> str:
        return f"<sld {a}>" + "".join(f"<a:p><a:r><a:t>{t}</a:t></a:r></a:p>" for t in lines) + "</sld>"

    return zip_bytes({
        "ppt/slides/slide1.xml": slide("Warehouse layout redesign", "Travel time fell after the change"),
        "ppt/slides/slide2.xml": slide("Risks and next steps", "Two suppliers are not confirmed"),
    })


def odf_bytes(body: str) -> bytes:
    return zip_bytes({"content.xml": (
        '<office:document-content xmlns:office="urn:o" xmlns:text="urn:t" xmlns:table="urn:tb" '
        f'xmlns:draw="urn:d"><office:body>{body}</office:body></office:document-content>'
    )})


NOTEBOOK = json.dumps({
    "metadata": {"kernelspec": {"language": "python"}},
    "cells": [
        {"cell_type": "markdown", "source": ["# Churn study\n", "We model which customers leave and why."]},
        {"cell_type": "code", "source": "import pandas as pd\nfrom sklearn.model_selection import train_test_split\n"
                                       "def clean(df):\n    return df.dropna()\n"},
    ],
}).encode()

STEP = b"""ISO-10303-21;
HEADER;FILE_SCHEMA(('AP214'));ENDSEC;DATA;
#10=PRODUCT('1','Gear housing','',(#2));
#11=PRODUCT('2','Input shaft','',(#2));
#20=NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','','',#10,#11,$);
ENDSEC;END-ISO-10303-21;"""
IFC = b"""ISO-10303-21;HEADER;FILE_SCHEMA(('IFC4'));ENDSEC;DATA;
#1=IFCBUILDINGSTOREY('a',#2,'Ground floor',$);
#2=IFCWALL('b',#2,'W1');#3=IFCWALL('c',#2,'W2');#4=IFCBEAM('d',#2,'B1');
ENDSEC;"""
DXF = b"0\nSECTION\n2\nENTITIES\n0\nLINE\n8\nFOUNDATION\n0\nCIRCLE\n8\nPIPES\n0\nENDSEC\n0\nEOF\n"

#: One file for each format; the key's extension is what is under test.
SAMPLES: dict[str, bytes] = {
    "app.py": b"import django\ndef pay():\n    return 1\n",
    "part.stl": b"solid bracket\n facet normal 0 0 1\n endfacet\nendsolid",
    "mesh_binary.stl": b"\x00" * 80 + struct.pack("<I", 1) + b"\x00" * 50,
    "gearbox.step": STEP, "gearbox.stp": STEP, "house.ifc": IFC, "site.dxf": DXF,
    "part.iges": b" " * 72 + b"S      1\n", "part.igs": b" " * 72 + b"S      1\n",
    "bracket.obj": b"o Bracket\nv 0 0 0\n",
    "board.kicad_sch": b'(kicad_sch (property "Value" "STM32F103"))',
    "board.kicad_pcb": b'(kicad_pcb (net 1 "GND") (net 2 "VCC"))',
    "report.pdf": pdf_bytes(), "report.docx": docx_bytes(), "deck.pptx": pptx_bytes(),
    "model.xlsx": xlsx_bytes(), "model.xlsm": xlsx_bytes(),
    "notes.odt": odf_bytes("<text:h>Site safety plan</text:h><text:p>Everyone signs in before work.</text:p>"),
    "deck.odp": odf_bytes("<draw:page><text:p>Launch plan</text:p><text:p>Two cities first</text:p></draw:page>"),
    "sheet.ods": odf_bytes(
        '<table:table table:name="Costs"><table:table-row><table:table-cell><text:p>Item</text:p>'
        "</table:table-cell><table:table-cell><text:p>Amount</text:p></table:table-cell></table:table-row>"
        '<table:table-row><table:table-cell table:formula="of:=SUM([.B1:.B9])"/></table:table-row></table:table>'
    ),
    "README.md": b"# Shop\n\nA small shop that takes orders and sends invoices.\n",
    "notes.rst": b"Usage\n=====\n\nRun the solver with a mesh file.\n",
    "page.html": b"<html><script>evil()</script><h1>Menu</h1><p>Weekly menu with prices and dishes.</p></html>",
    "page.htm": b"<h1>Menu</h1>", "paper.tex": b"\\section{Method}\nWe fit a linear model to the data.\n",
    "memo.rtf": rb"{\rtf1{\fonttbl{\f0 Arial;}}Quarterly stock count memo\par All shelves were counted.}",
    "data.csv": b"region,units,revenue\nnorth,3,40\n", "data.tsv": b"gene\tcount\nabc\t3\n",
    "study.ipynb": NOTEBOOK,
    "api.json": b'{"openapi": "3.0", "paths": {"/orders": {}}}',
    "rows.jsonl": b'{"id": 1}\n{"id": 2}\n', "map.geojson": b'{"type": "FeatureCollection"}',
    "deploy.yaml": b"apiVersion: v1\nkind: Deployment\n", "a.yml": b"name: x\n",
    "layout.xml": b"<a><b>1</b></a>", "conf.toml": b"[tool]\nname = 'x'\n",
    "flow.bpmn": b'<bpmn:userTask id="1" name="Approve invoice"/>',
    "route.kml": b"<kml><name>Depot</name></kml>", "ride.gpx": b"<gpx><name>Trail</name></gpx>",
    "main.tf": b'resource "aws_s3_bucket" "b" {}\n', "main.tfvars": b'region = "x"\n',
    "main.hcl": b'a = 1\n', "main.bicep": b"resource sa 'Microsoft.Storage/storageAccounts@2023' = {}\n",
    "nested.zip": zip_bytes({"inner.py": b"x = 1\n"}),
}
