"""Small trade papers with shapes that the 83 drawn ones do not have. Each shape was read wrongly once, by the app or by a repair of it, and no count
moved: parties on one line, a total below the goods, colons in a line of their own, a number of another paper beside its date, a second page with a date
beside the signature. Companies, numbers and goods are made up here."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

Paper = dict[str, Any]


def _page(lines: list[Any]) -> str:
    """A line is a paragraph, a list of lists a table with column names, a text that begins with "#" the title."""
    out = []
    for line in lines:
        if isinstance(line, list):
            head, *rows = line
            cells = lambda tag, row: "<tr>" + "".join(f"<{tag}>{html.escape(cell)}</{tag}>" for cell in row) + "</tr>"  # noqa: E731
            out.append(f"<table>{cells('th', head)}{''.join(cells('td', row) for row in rows)}</table>")
        else:
            out.append(f"<h1>{html.escape(line[1:].strip())}</h1>" if line.startswith("#") else f"<p>{html.escape(line)}</p>")
    return "\n".join(out)


def _pdf(pages: list[list[tuple[int, str]]]) -> bytes:
    """A PDF as an office program writes it from tab stops: every piece of a line stands at its own place. One letter is six points wide."""
    objects: list[str] = ["<< /Type /Catalog /Pages 2 0 R >>", "", f"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding /FirstChar 32 /LastChar 255 /Widths [{' '.join(['600'] * 224)}] >>"]
    kids = []
    for lines in pages:
        said, y = [], 780
        for line in lines:
            said += [f"BT /F1 10 Tf 1 0 0 1 {x} {y} Tm ({text.replace(chr(92), chr(92) * 2).replace('(', chr(92) + '(').replace(')', chr(92) + ')')}) Tj ET" for x, text in line]
            y -= 18
        stream = "\n".join(said)
        objects.append(f"<< /Length {len(stream.encode('cp1252'))} >>\nstream\n{stream}\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, places = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        places.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("cp1252")
    table = "".join(f"{place:010d} 00000 n \n" for place in places)
    return out + f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF\n".encode("cp1252")


def _goods(*rows: tuple[str, float, float, float]) -> list[dict[str, Any]]:
    return [{"description": name, "quantity": count, "unit_price": price, "total_amount": total} for name, count, price, total in rows]


SIDES = {"shipper": "Shipper", "consignee": "Consignee", "notify_party": "Notify party", "carrier": "Carrier"}
# where a paper prints other words above its parties; the seller of the letterhead has none
SIDES_OF = {"letterhead": {"shipper": "", "consignee": "Buyer"}, "total_below": {"shipper": "Verkäufer", "consignee": "Käufer"}, "scadenza": {"shipper": "Venditore", "consignee": "Acquirente"},
            "vencimento": {"shipper": "Vendedor", "consignee": "Comprador"}, "signed_later": {"shipper": "Seller", "consignee": "Buyer"},
            "column_names": {"shipper": "", "consignee": "Bill to"}, "typed": {"shipper": "", "consignee": "Buyer"}, "devise": {"shipper": "Vendeur", "consignee": "Acheteur"}, "deliver_by": {"shipper": "Supplier", "consignee": "Buyer"},
            "head_amount": {"shipper": "", "consignee": "Bill to"}, "two_ways": {"shipper": "", "consignee": "Customer"}, "monto": {"shipper": "Vendedor", "consignee": "Facturar a"}, "long_head": {"shipper": "", "consignee": "Bill to"}, "signed_row": SIDES, "one_service": {"shipper": "", "consignee": "Customer"},
            "plain": {"shipper": "", "consignee": "Buyer"}, "albaran": {"shipper": "", "consignee": "Cliente"}}
MUGS = _goods(("Pump 4100", 2, 2500.0, 5000.0), ("Seal kit", 10, 750.0, 7500.0))
# stem, form, language, what stands on the paper (or on its pages), what is printed
NO_FIELD = {"Company No.", "Customer No.", "Deposit paid", "Title"}  # printed, and the app has no field for it; it has to stand nowhere
PAPERS: list[tuple[str, str, str, Any, dict[str, Any]]] = [
    ("letterhead", "CI", "en", [
        "# COMMERCIAL INVOICE", "Oak Ltd.", "Address: 1 Dock Rd, Felixstowe IP11 3SY", "Invoice No.: OAK-2026-0815", "Invoice date: 10 June 2026", "Buyer: Elm GmbH", "B/L: HLCUHAM123456", "Letter of credit: M04B1606NS00123",
        [["Description", "Quantity", "Unit price", "Amount"], ["Pump 4100", "2", "2,500.00", "5,000.00"], ["Seal kit", "10", "750.00", "7,500.00"]],
        "Subtotal: EUR 12,500.00", "VAT: EUR 2,500.00", "Total price: EUR 15,000.00", "For and on behalf of Oak Ltd.", "John Smith"],
     {"metadata": {"invoice_number": "OAK-2026-0815", "issue_date": "2026-06-10", "currency": "EUR", "related_bl_number": "HLCUHAM123456", "related_lc_number": "M04B1606NS00123"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Rd, Felixstowe IP11 3SY"}, "consignee": {"name": "Elm GmbH"}}, "line_items": MUGS,
      "summary": {"total_items_amount": 12500.0, "total_tax": 2500.0, "grand_total_amount": 15000.0, "signatory": "John Smith"}}),
    ("total_below", "CI", "de", [
        "# HANDELSRECHNUNG", "Rechnungsnummer: 2026-077", "Rechnungsdatum: 12.06.2026", "Verkäufer: Talwerk GmbH", "Käufer: Elm Trading Ltd.", "Bestellnummer: PO-4500012345 vom 02.06.2026",
        [["Beschreibung", "Menge", "Einzelpreis", "Betrag"], ["Pumpe 4100", "2", "2.500,00", "5.000,00"], ["Dichtungssatz", "10", "750,00", "7.500,00"]], "Gesamtpreis: 12.500,00 EUR", "Zahlbar bis: 12.07.2026"],
     {"metadata": {"invoice_number": "2026-077", "issue_date": "2026-06-12", "currency": "EUR", "reference_po_number": "PO-4500012345", "due_date": "2026-07-12"},
      "parties": {"shipper": {"name": "Talwerk GmbH"}, "consignee": {"name": "Elm Trading Ltd."}}, "line_items": _goods(("Pumpe 4100", 2, 2500.0, 5000.0), ("Dichtungssatz", 10, 750.0, 7500.0)), "summary": {"grand_total_amount": 12500.0}}),
    ("one_line_parties", "BL", "en", [
        "# BILL OF LADING", "B/L No.: ASHL-889123", "Date of issue: 14 June 2026", "Shipper: Oak Ltd.", "Consignee: Elm GmbH", "Notify party: Birch Logistics BV", "Carrier: Ash Lines", "Vessel: MSC ANNA", "Port of loading: Felixstowe", "Port of discharge: Hamburg",
        "Container No.: MSKU1234565", "Seal No.: HL-998812", "Number of packages: 40 cartons", "Description of goods: Ceramic mugs", "Gross weight: 920 kg", "Measurement: 12.5 CBM"],
     {"metadata": {"bl_number": "ASHL-889123", "issue_date": "2026-06-14"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}, "notify_party": {"name": "Birch Logistics BV"}, "carrier": {"name": "Ash Lines"}},
      "shipping_details": {"vessel_flight": "MSC ANNA", "port_of_loading": "Felixstowe", "port_of_discharge": "Hamburg"},
      "cargo_details": [{"container_number": "MSKU1234565", "seal_number": "HL-998812", "number_of_packages": "40 cartons", "description_of_goods": "Ceramic mugs", "gross_weight_kg": 920.0, "measurement_cbm": 12.5}]}),
    ("other_numbers", "PL", "en", [
        "# PACKING LIST", "Packing list No.: PL-2026-0815", "Date: 10 June 2026", "Invoice No.: OAK-2026-0815", "Company No.: SC123456", "Customer No.: SC10442", "Shipper: Oak Ltd.", "Consignee: Elm GmbH", "Vessel/Flight: CI5061",
        "Port of discharge: Hamburg", "Total packages: 12 cartons", "Total net weight: 860.5 kg", "Total gross weight: 920 kg"],
     {"metadata": {"packing_list_number": "PL-2026-0815", "issue_date": "2026-06-10", "related_invoice_number": "OAK-2026-0815"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}},
      "shipping_details": {"flight": "CI5061", "port_of_discharge": "Hamburg"}, "summary": {"number_of_packages": "12 cartons", "total_net_weight_kg": 860.5, "total_gross_weight_kg": 920.0}}),
    ("scadenza", "CI", "it", [
        "# FATTURA COMMERCIALE", "Numero fattura: 2026/118", "Data: 12/06/2026", "Scadenza: 12/07/2026", "Venditore:", "Nome: Officine Aurora S.r.l.", "Indirizzo: Via Torino 48, 20123 Milano", "Partita IVA: IT 08123450964", "Acquirente:", "Nome: Elm GmbH",
        [["Descrizione", "Quantità", "Prezzo unitario", "Importo"], ["Pompa 4100", "2", "250,00", "500,00"], ["Guarnizione", "10", "75,00", "750,00"]], "Totale: 1.250,00 EUR"],
     {"metadata": {"invoice_number": "2026/118", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "EUR"},
      "parties": {"shipper": {"name": "Officine Aurora S.r.l.", "address": "Via Torino 48, 20123 Milano", "tax_id": "IT 08123450964"}, "consignee": {"name": "Elm GmbH"}},
      "line_items": _goods(("Pompa 4100", 2, 250.0, 500.0), ("Guarnizione", 10, 75.0, 750.0)), "summary": {"grand_total_amount": 1250.0}}),
    ("vencimento", "CI", "pt", [
        "# FATURA COMERCIAL", "Fatura n.º: 2026/77", "Data de emissão: 12/06/2026", "Vencimento: 12/07/2026", "Vendedor: Corticeira do Vale, Lda.", "Comprador: Elm GmbH",
        [["Descrição", "Quantidade", "Preço unitário", "Valor"], ["Rolhas de cortiça", "20", "25,00", "500,00"], ["Painel de cortiça", "10", "75,00", "750,00"]], "Total: 1.250,00 EUR"],
     {"metadata": {"invoice_number": "2026/77", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "EUR"}, "parties": {"shipper": {"name": "Corticeira do Vale, Lda."}, "consignee": {"name": "Elm GmbH"}},
      "line_items": _goods(("Rolhas de cortiça", 20, 25.0, 500.0), ("Painel de cortiça", 10, 75.0, 750.0)), "summary": {"grand_total_amount": 1250.0}}),
    ("aligned_colons", "BL", "en", {"pages": [[[(200, "BILL OF LADING")], *([(72, name), (200, ":"), (218, value)] for name, value in (
        ("B/L No.", "ASHL-889124"), ("Date of issue", "15 June 2026"), ("Shipper", "Oak Ltd."), ("Consignee", "Elm GmbH"), ("Carrier", "Ash Lines"), ("Vessel", "MSC ANNA"), ("Port of loading", "Felixstowe"), ("Port of discharge", "Hamburg"),
        ("Description", "Ceramic mugs"), ("Gross weight", "920 kg")))]]},
     {"metadata": {"bl_number": "ASHL-889124", "issue_date": "2026-06-15"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}, "carrier": {"name": "Ash Lines"}},
      "shipping_details": {"vessel_flight": "MSC ANNA", "port_of_loading": "Felixstowe", "port_of_discharge": "Hamburg"}, "cargo_details": [{"description_of_goods": "Ceramic mugs", "gross_weight_kg": 920.0}]}),
    ("signed_later", "CI", "en", {"pages": [
        [[(200, "COMMERCIAL INVOICE")], [(72, "Seller: Oak Ltd.")], [(72, "Buyer: Elm GmbH")], [], [(72, "Invoice No."), (200, "Invoice date"), (330, "Customer No.")], [(72, "OAK-2026-0816"), (200, "10.06.2026"), (330, "10234")], [],
         [(72, "Description"), (260, "Quantity"), (350, "Unit price"), (450, "Amount")], [(72, "Pump 4100"), (260, "2"), (350, "2,500.00"), (450, "5,000.00")], [(72, "Seal kit"), (260, "10"), (350, "750.00"), (450, "7,500.00")]],
        [[(72, "Subtotal: EUR 12,500.00")], [(72, "Total amount: EUR 12,500.00")], [(72, "Terms of payment: 30 days net")], [], [(72, "Date: 15.06.2026")], [(72, "Authorised signature: John Smith")]]]},
     {"metadata": {"invoice_number": "OAK-2026-0816", "issue_date": "2026-06-10", "currency": "EUR", "payment_terms": "30 days net", "signatory": "John Smith"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}}, "line_items": MUGS,
      "summary": {"total_items_amount": 12500.0, "grand_total_amount": 12500.0}}),
    # the name of a column is no title, and what follows is drawn after the fifth reading: money that is not the total, a rate, two currencies, an address below the buyer
    ("column_names", "CI", "en", {"pages": [[[(72, "Oak Ltd.")], [(72, "1 Dock Road, Felixstowe IP11 3SY")], [(200, "INVOICE")], [], [(72, "Invoice No."), (190, "Date"), (310, "Purchase Order"), (450, "Terms")],
        [(72, "2026-4711"), (190, "12 June 2026"), (310, "4500012345"), (450, "30 days")], [], [(72, "Bill to:")], [(72, "Elm GmbH")], [],
        [(72, "Description"), (260, "Quantity"), (350, "Unit price"), (450, "Amount")], [(72, "Pump 4100"), (260, "2"), (350, "2,500.00"), (450, "5,000.00")], [(72, "Seal kit"), (260, "10"), (350, "750.00"), (450, "7,500.00")], [],
        [(72, "Total USD 12,500.00")]]]},
     {"metadata": {"invoice_number": "2026-4711", "issue_date": "2026-06-12", "currency": "USD", "reference_po_number": "4500012345", "payment_terms": "30 days"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Road, Felixstowe IP11 3SY"}, "consignee": {"name": "Elm GmbH"}}, "line_items": MUGS, "summary": {"grand_total_amount": 12500.0}}),
    ("typed", "CI", "en", [
        "# COMMERCIAL INVOICE", "Oak Ltd.", "Invoice No.: 2026-4712", "Date: 12 June 2026", "Buyer: Elm GmbH", "Address: Lindenallee 21, 04109 Leipzig, Germany", "Port of loading: Felixstowe", "Exchange rate: KRW 1,350.50",
        [["Description", "Quantity", "Unit price", "Amount"], ["Pump 4100", "2", "2,500.00", "5,000.00"], ["Seal kit", "10", "750.00", "7,500.00"]],
        "FOB value: USD 12,500.00", "Freight: USD 450.00", "Insurance: USD 50.00", "CIF value: USD 13,000.00", "Deposit paid: USD 3,750.00", "For and on behalf of Oak Ltd.", "Name: John Smith", "Title: Export Manager"],
     {"metadata": {"invoice_number": "2026-4712", "issue_date": "2026-06-12", "currency": "USD", "exchange_rate": 1350.5, "signatory": "John Smith"},
      "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH", "address": "Lindenallee 21, 04109 Leipzig, Germany"}}, "shipping_details": {"port_of_loading": "Felixstowe"}, "line_items": MUGS,
      "summary": {"total_items_amount": 12500.0, "freight_charge": 450.0, "insurance": 50.0, "grand_total_amount": 13000.0}}),
    ("devise", "CI", "fr", [
        "# FACTURE", "Facture n° : 2026-0931", "Date de facture : 12/06/2026", "Vendeur : Ateliers Merisier SAS", "Acheteur : Elm GmbH",
        [["Désignation", "Quantité", "Prix unitaire USD", "Montant USD"], ["Table en chêne", "2", "2 500,00", "5 000,00"], ["Chaise", "10", "750,00", "7 500,00"]], "Total USD : 12 500,00", "Ateliers Merisier SAS au capital de 40 000 €"],
     {"metadata": {"invoice_number": "2026-0931", "issue_date": "2026-06-12", "currency": "USD"}, "parties": {"shipper": {"name": "Ateliers Merisier SAS"}, "consignee": {"name": "Elm GmbH"}},
      "line_items": _goods(("Table en chêne", 2, 2500.0, 5000.0), ("Chaise", 10, 750.0, 7500.0)), "summary": {"grand_total_amount": 12500.0}}),
    ("deliver_by", "PO", "en", [
        "# PURCHASE ORDER", "PO No.: PO-2026-118", "Order date: 12 June 2026", "Buyer: Elm GmbH", "Supplier: Oak Ltd.", "Deliver by: 30 June 2026",
        [["Description", "Quantity", "Unit price", "Amount"], ["Pump 4100", "2", "2,500.00", "5,000.00"], ["Seal kit", "10", "750.00", "7,500.00"]], "Total: USD 12,500.00"],
     {"metadata": {"po_number": "PO-2026-118", "issue_date": "2026-06-12", "currency": "USD", "delivery_date": "2026-06-30"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}}, "line_items": MUGS,
      "summary": {"grand_total_amount": 12500.0}}),
    # the most ordinary title says no form that a list of titles knows. The repair of the names of columns made a debit note of such an invoice, by its line "Invoice date"
    ("plain", "CI", "en", [
        "Oak Ltd.", "1 Dock Road, Felixstowe IP11 3SY", "# INVOICE", "Invoice No.: 2026-4713", "Invoice date: 12 June 2026", "Buyer: Elm GmbH", "Address: 5 Elm Street, 20095 Hamburg",
        [["Description", "Quantity", "Unit price", "Amount"], ["Pump 4100", "2", "2,500.00", "5,000.00"], ["Seal kit", "10", "750.00", "7,500.00"]], "Total: USD 12,500.00", "Due date: 12 July 2026"],
     {"metadata": {"invoice_number": "2026-4713", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "USD"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Road, Felixstowe IP11 3SY"}, "consignee": {"name": "Elm GmbH", "address": "5 Elm Street, 20095 Hamburg"}}, "line_items": MUGS, "summary": {"grand_total_amount": 12500.0}}),
    ("albaran", "CI", "es", {"pages": [[[(72, "Corcho Norte S.L.")], [(72, "Calle Mayor 7, 06002 Badajoz")], [(200, "FACTURA")], [], [(72, "Factura n.º"), (190, "Fecha"), (300, "Albarán"), (420, "Condiciones de pago")],
        [(72, "2026/311"), (190, "12/06/2026"), (300, "A-20417"), (420, "30 días")], [], [(72, "Cliente:")], [(72, "Elm GmbH")], [],
        [(72, "Descripción"), (260, "Cantidad"), (350, "Precio unitario"), (460, "Importe")], [(72, "Tapones de corcho"), (260, "20"), (350, "25,00"), (460, "500,00")], [(72, "Panel de corcho"), (260, "10"), (350, "75,00"), (460, "750,00")], [],
        [(72, "Total EUR 1.250,00")]]]},
     {"metadata": {"invoice_number": "2026/311", "issue_date": "2026-06-12", "currency": "EUR", "payment_terms": "30 días", "delivery_note_number": "A-20417"},
      "parties": {"shipper": {"name": "Corcho Norte S.L.", "address": "Calle Mayor 7, 06002 Badajoz"}, "consignee": {"name": "Elm GmbH"}},
      "line_items": _goods(("Tapones de corcho", 20, 25.0, 500.0), ("Panel de corcho", 10, 75.0, 750.0)), "summary": {"grand_total_amount": 1250.0}}),
    # drawn after the sixth reading, before the repair: the sum in the head of the paper, two headings above one company, a number below a heading, a line for the
    # signature with a date of its own, an address that begins like the code of a paper
    ("head_amount", "CI", "en", {"pages": [[[(72, "Oak Ltd.")], [(72, "1 Dock Road, Felixstowe IP11 3SY")], [(200, "INVOICE")], [], [(72, "Invoice No."), (190, "Date"), (310, "Due date"), (450, "Amount (USD)")],
        [(72, "2026-4714"), (190, "12 June 2026"), (310, "12 July 2026"), (450, "12,500.00")], [], [(72, "Bill to:")], [(72, "Elm FZE")], [(72, "PO Box 17000, Dubai")], [],
        [(72, "Description"), (260, "Quantity"), (350, "Unit price"), (450, "Amount")], [(72, "Pump 4100"), (260, "2"), (350, "2,500.00"), (450, "5,000.00")], [(72, "Seal kit"), (260, "10"), (350, "750.00"), (450, "7,500.00")], [],
        [(72, "Name"), (260, "Signature"), (450, "Date")], [(72, "John Smith"), (260, "J. Smith"), (450, "15 June 2026")]]]},
     {"metadata": {"invoice_number": "2026-4714", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "USD", "signatory": "John Smith"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Road, Felixstowe IP11 3SY"}, "consignee": {"name": "Elm FZE", "address": "PO Box 17000, Dubai"}}, "line_items": MUGS, "summary": {"grand_total_amount": 12500.0}}),
    ("two_ways", "CI", "en", [
        "Oak Ltd.", "1 Dock Road, Felixstowe IP11 3SY", "# INVOICE", "Invoice No.: 2026-4715", "Invoice date: 12 June 2026", "Customer", "Customer number 10234", "Elm GmbH", "Ship to", "Birch Logistics BV",
        [["Description", "Quantity", "Unit price", "Amount"], ["Pump 4100", "2", "2,500.00", "5,000.00"], ["Seal kit", "10", "750.00", "7,500.00"]], "Total: USD 12,500.00", "For and on behalf of Oak Ltd.", "John Smith"],
     {"metadata": {"invoice_number": "2026-4715", "issue_date": "2026-06-12", "currency": "USD"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Road, Felixstowe IP11 3SY"}, "consignee": {"name": "Elm GmbH"}}, "line_items": MUGS, "summary": {"grand_total_amount": 12500.0, "signatory": "John Smith"}}),
    ("monto", "CI", "es", {"pages": [[[(200, "FACTURA")], [], [(72, "Nº factura"), (190, "Fecha de factura"), (320, "Vencimiento"), (440, "Total (EUR)")], [(72, "2026/312"), (190, "12/06/2026"), (320, "12/07/2026"), (440, "1.250,00")], [],
        [(72, "Vendedor: Corcho Norte S.L.")], [(72, "Facturar a:")], [(72, "Elm GmbH")], [(72, "Lindenallee 21, 04109 Leipzig")], [],
        [(72, "Descripción"), (260, "Cantidad"), (350, "Precio unitario"), (460, "Importe")], [(72, "Tapones de corcho"), (260, "20"), (350, "25,00"), (460, "500,00")], [(72, "Panel de corcho"), (260, "10"), (350, "75,00"), (460, "750,00")]]]},
     {"metadata": {"invoice_number": "2026/312", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "EUR"},
      "parties": {"shipper": {"name": "Corcho Norte S.L."}, "consignee": {"name": "Elm GmbH", "address": "Lindenallee 21, 04109 Leipzig"}},
      "line_items": _goods(("Tapones de corcho", 20, 25.0, 500.0), ("Panel de corcho", 10, 75.0, 750.0)), "summary": {"grand_total_amount": 1250.0}}),
    # drawn after the seventh reading, before the repair of the repair: a number sign for the number, an address in several lines with a telephone and a tax number below it,
    # the number of a house that looks like that of a customer; who signs for a carrier, and a date of issue that stands in the row of the signature; one service as the only line
    ("long_head", "CI", "en", {"pages": [[[(72, "Oak Ltd.")], [(72, "1 Dock Road")], [(72, "Felixstowe IP11 3SY")], [(72, "Tel +44 1394 555014")], [(200, "INVOICE")], [], [(72, "Invoice #"), (190, "Date"), (310, "Payment due")],
        [(72, "2026-4716"), (190, "12 June 2026"), (310, "12 July 2026")], [], [(72, "Bill to:")], [(72, "Aurora S.r.l.")], [(72, "Via Garibaldi n. 24")], [(72, "20121 Milano")], [],
        [(72, "Description"), (260, "Quantity"), (350, "Unit price"), (450, "Amount")], [(72, "Pump 4100"), (260, "2"), (350, "2,500.00"), (450, "5,000.00")], [(72, "Seal kit"), (260, "10"), (350, "750.00"), (450, "7,500.00")], [],
        [(72, "Total USD 12,500.00")], [], [(72, "For and on behalf of Oak Ltd.")], [(72, "Authorized Representative")]]]},
     {"metadata": {"invoice_number": "2026-4716", "issue_date": "2026-06-12", "due_date": "2026-07-12", "currency": "USD"},
      "parties": {"shipper": {"name": "Oak Ltd.", "address": "1 Dock Road, Felixstowe IP11 3SY"}, "consignee": {"name": "Aurora S.r.l.", "address": "Via Garibaldi n. 24, 20121 Milano"}}, "line_items": MUGS, "summary": {"grand_total_amount": 12500.0}}),
    ("signed_row", "BL", "en", {"pages": [[[(200, "BILL OF LADING")], [], [(72, "B/L No.: ASHL-889125")], [(72, "Shipper: Oak Ltd.")], [(72, "Consignee: Elm GmbH")], [(72, "Carrier: Ash Lines")], [(72, "Vessel: MSC ANNA")], [(72, "Port of loading: Felixstowe")],
        [(72, "Port of discharge: Hamburg")], [(72, "Description: Ceramic mugs")], [(72, "Gross weight: 920 kg")], [], [(72, "Place of issue"), (230, "Date of issue"), (400, "Signed by")], [(72, "Felixstowe"), (230, "16 June 2026"), (400, "John Smith")], [],
        [(72, "Signed for the Carrier")], [(72, "Ash Lines")]]]},
     {"metadata": {"bl_number": "ASHL-889125", "issue_date": "2026-06-16", "signatory": "John Smith"}, "parties": {"shipper": {"name": "Oak Ltd."}, "consignee": {"name": "Elm GmbH"}, "carrier": {"name": "Ash Lines"}},
      "shipping_details": {"vessel_flight": "MSC ANNA", "port_of_loading": "Felixstowe", "port_of_discharge": "Hamburg"}, "cargo_details": [{"description_of_goods": "Ceramic mugs", "gross_weight_kg": 920.0}]}),
    ("one_service", "CI", "en", [
        "Birch Logistics BV", "Havenweg 12, 3089 Rotterdam", "# INVOICE", "Invoice No.: 2026-4717", "Invoice date: 12 June 2026", "Customer: Elm GmbH",
        [["Date", "Particulars", "Amount"], ["3 June 2026", "Customs clearance", "500.00"]], "VAT 19%: 95.00", "Total: EUR 595.00"],
     {"metadata": {"invoice_number": "2026-4717", "issue_date": "2026-06-12", "currency": "EUR"},
      "parties": {"shipper": {"name": "Birch Logistics BV", "address": "Havenweg 12, 3089 Rotterdam"}, "consignee": {"name": "Elm GmbH"}}, "line_items": [{"description": "Customs clearance", "total_amount": 500.0}],
      "summary": {"total_tax": 95.0, "grand_total_amount": 595.0}}),
]


def write(folder: Path) -> list[Paper]:
    """The files, and of each what is printed on it, in the form of the papers of logis-center's data set."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for stem, code, lang, shown, raw in PAPERS:
        if isinstance(shown, dict):
            (file := folder / f"{stem}.pdf").write_bytes(_pdf(shown["pages"]))
        else:
            (file := folder / f"{stem}.html").write_text(f"<html><head><meta charset=\"utf-8\"></head><body>{_page(shown)}</body></html>", encoding="utf-8")
        number = next(value for name, value in raw["metadata"].items() if name in ("invoice_number", "bl_number", "packing_list_number", "po_number"))
        out.append({"stem": f"little {stem}", "code": code, "lang": lang, "file": file, "raw": raw, "truth": {"doc_number": [number]}, "headings": {who: SIDES_OF.get(stem, SIDES)[who] for who in raw["parties"]}})
    return out


def plan(papers: list[Paper], file: Path) -> None:
    """What the app is asked to do: open each file, as a user does."""
    file.write_text("".join(json.dumps({"id": paper["stem"], "kind": "document", "path": paper["file"].resolve().as_posix(), "mode": "shipping"}) + "\n" for paper in papers), encoding="utf-8", newline="\n")
