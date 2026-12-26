import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("count_papers", ROOT / "scripts" / "count_papers.py")
count_papers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(count_papers)

READ, FILLED = "필드에 배정", "모델로 채우기"
LISTED = ["doc_number", "party_role", "currency", "issue_date", "sender_name", "sender_address", "party_name", "party_address", "quantity", "item_gross_weight", "origin_criterion", "package_unit", "item_package_type", "place_delivery"]


def same(told, saved):
    return str(told).casefold() == str(saved).casefold()


class CountPapersTests(unittest.TestCase):
    INVOICE = {
        "document_title": "Commercial Invoice", "metadata": {"invoice_number": "CI-1", "currency": "EUR", "document_code": "CI"},
        "parties": {"shipper": {"name": "Tanneurs du Sud", "address": "9 Quai Nord, Lyon"}, "carrier": {"name": "Nordsee Linien GmbH"}, "insurer": {"name": "Ponant SA"}},
        "items": [{"item_code": "A", "quantity": "480 PCS", "gross_weight_kg": 612.5}, {"item_code": "B", "quantity": "240 PCS", "gross_weight_kg": 143.0}],
        "summary": {"total_gross_weight_kg": 755.5, "freight_charge": 0.0},
    }
    ROWS = [{"item_code": "A", "quantity": 480, "unit": "PCS", "item_gross_weight": 612.5}, {"item_code": "B", "quantity": 240, "unit": "PCS", "item_gross_weight": 143.0}]
    SAVED = {"doc_number": "CI-1", "currency": "EUR", "parties": {"sender_name": "Tanneurs du Sud", "sender_address": "9 Quai Nord, Lyon"}, "other_parties": [{"party_role": "Carrier", "party_name": "Nordsee Linien GmbH"}, {"party_role": "Assureur", "party_name": "Ponant SA"}],
             "weight_gross": 755.5, "line_items": ROWS}

    HEADINGS = {"shipper": "Exportateur", "carrier": "Transporteur", "insurer": "Assureur"}

    def count(self, data, kind="CI", raw=None, number="CI-1", known=frozenset()):
        paper = {"stem": "One", "code": "CI", "raw": raw or self.INVOICE, "truth": {"doc_number": [number]}}
        items = [] if data is None else [{"type": kind, "data": data}]
        return count_papers.checks(paper, {"items": items}, same, lambda a, b: a == b, set(known), LISTED, self.HEADINGS)

    def wrong(self, data, stage=READ, **more):
        return [name.split(" ", 1)[1] for name, ok in self.count(data, **more)[0][stage].items() if not ok]

    def test_every_printed_value_is_asked_for_in_the_record_of_its_paper(self):
        """The names of the parties, the address, the tax number, the form: a third of what the papers print had never been asked for, and nobody saw it lost."""
        found, made_up = self.count(self.SAVED)
        self.assertEqual((made_up, self.wrong(self.SAVED), self.wrong(self.SAVED, FILLED)), ([], [], []))
        self.assertEqual(sorted(name.split(" ", 1)[1] for name in found[READ]), sorted([
            "the form", "invoice_number", "currency", "shipper name", "shipper address", "carrier name", "insurer name", "total_gross_weight_kg",
            *(f"{name} of line {line}" for name in ("item_code", "quantity", "quantity word", "gross_weight_kg") for line in (1, 2))]))
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": []}), ["carrier name", "insurer name"])
        self.assertEqual(self.wrong(self.SAVED | {"weight_gross": None}), ["total_gross_weight_kg"], "the weights of the lines are not the total")

    def test_a_name_that_no_table_knows_stops_the_count(self):
        with self.assertRaises(KeyError):
            count_papers.printed({"metadata": {"seal_of_the_king": "7"}})

    def test_the_form_of_a_paper_is_counted(self):
        """An insurance policy that called itself "IP" was read as a bill of lading. The counter for papers left that check out."""
        found = self.count(self.SAVED, kind="BL")[0]
        self.assertEqual((found["유형 정하기"], found[READ]["One the form"]), ({"One": False}, False))

    def test_a_value_belongs_to_its_line(self):
        """The numbers of two lines exchanged, and the count was the same as before: every value stood somewhere in the record."""
        a, b = self.ROWS
        lines = lambda *rows, **more: self.wrong(self.SAVED | {"line_items": list(rows)} | more)  # noqa: E731
        self.assertEqual((lines(a, b), lines(b, a)), ([], []), "whichever row comes first")
        self.assertEqual(lines(a | {"quantity": 240}, b | {"quantity": 480}), ["quantity of line 1", "quantity of line 2"])
        self.assertEqual(lines(a), ["item_code of line 2", "quantity word of line 2", "quantity of line 2", "gross_weight_kg of line 2"], "a line that was lost has nothing right")
        self.assertEqual(lines(a, b | {"item_gross_weight": 755.5}, weight_gross=None), ["gross_weight_kg of line 2", "total_gross_weight_kg"], "the total is the paper's")
        alone = {"metadata": {"invoice_number": "CI-1"}, "items": [{"item_code": "A", "quantity": 480}]}
        self.assertEqual(self.wrong({"doc_number": "CI-1", "item_code": "A", "cargo": {"quantity": 480}}, raw=alone), [], "the only line of a paper may stand in its head")

    def test_the_goods_of_a_certificate_are_lines_too(self):
        """The weights of the two goods exchanged on every certificate, and no check noticed: any row had one of them."""
        raw = {"metadata": {"certificate_number": "CO-1"}, "cargo_details": [{"description_of_goods": "Pumps", "hs_code": "8413", "gross_weight_kg": 3120.0}, {"description_of_goods": "Seals", "hs_code": "8484", "gross_weight_kg": 610.0}]}
        for weights, wrong in (((3120.0, 610.0), []), ((610.0, 3120.0), ["gross_weight_kg of line 1", "gross_weight_kg of line 2"])):
            rows = [{"description": name, "hs_code": code, "item_gross_weight": weight} for name, code, weight in zip(("Pumps", "Seals"), ("8413", "8484"), weights)]
            self.assertEqual(self.wrong({"doc_number": "CO-1", "line_items": rows}, raw=raw, number="CO-1"), wrong)

    def test_a_value_the_paper_does_not_print_was_made_up(self):
        """Every packing list was saved with a currency, and none prints one. Only what is printed was asked for, so nobody saw it."""
        raw = self.INVOICE | {"metadata": {"invoice_number": "CI-1"}}
        self.assertEqual(self.wrong(self.SAVED, FILLED, raw=raw), ["currency"])
        self.assertEqual(self.count(self.SAVED, raw=raw)[1], ["One currency=EUR"], "the letters of a company are no currency: Tanneurs")
        without = {name: value for name, value in self.SAVED.items() if name != "currency"}
        many, few = (self.count(data, raw=raw)[0][FILLED] for data in (self.SAVED, without))
        self.assertEqual((len(few), all(few.values())), (len(many), True), "who stops making things up has as many checks, and all are right")
        self.assertEqual(self.wrong(self.SAVED | {"line_items": [*self.ROWS, {"unit": "PCS"}]}, FILLED), ["no other lines"], "a line that no paper prints")
        self.assertEqual(self.wrong(self.SAVED | {"id": "7", "rel_ci": 77, "text": "This is", "created_at": 1}, FILLED), [], "what the app writes for itself")

    def test_every_field_that_holds_a_wrong_value_is_one_wrong_check(self):
        """There was one check for each part of the record: three invented values in the head of a paper were one, and mending two of them changed nothing."""
        self.assertEqual(self.wrong(self.SAVED | {"issue_date": "2026-01-01", "origin_criterion": "WO", "a_field_of_nobody": "x"}, FILLED), ["issue_date", "origin_criterion", "anything else"])

    def test_a_value_printed_for_another_field_is_in_the_wrong_one(self):
        """It was enough that the letters stood somewhere on the paper: five certificates had their own number as the criterion of origin, and all counts stayed as they were."""
        self.assertEqual(self.wrong(self.SAVED | {"origin_criterion": "CI-1", "place_delivery": "Lyon"}, FILLED), ["origin_criterion", "place_delivery"])
        swapped = self.SAVED | {"parties": {"sender_name": "Nordsee Linien GmbH"}, "other_parties": [{"party_name": "Tanneurs du Sud"}, self.SAVED["other_parties"][1]]}
        self.assertEqual((self.wrong(swapped), self.wrong(swapped, FILLED)), (["shipper name", "shipper address", "carrier name"], ["sender_name"]), "the carrier is not the shipper")

    def test_a_value_is_asked_for_at_its_own_field(self):
        """A ship could stand in four fields and a port in three, and one of them was enough. The ship taken out of all 55 papers was missed in nine."""
        raw = {"metadata": {"invoice_number": "CI-1"}, "shipping_details": {"vessel_flight": "HANBADA V.118S", "port_of_discharge": "Hamburg"}, "summary": {"grand_total_amount": 1040.0, "total_items_amount": 1000.0}}
        full = {"doc_number": "CI-1", "vessel": "HANBADA V.118S", "pod": "Hamburg", "amount": 1040.0, "amount_subtotal": 1000.0}
        self.assertEqual((self.wrong(full, raw=raw), self.wrong(full, FILLED, raw=raw)), ([], []))
        elsewhere = {"doc_number": "CI-1", "means_of_conveyance": "HANBADA V.118S", "voyage_number": "V.118S", "place_delivery": "Hamburg", "amount": 1000.0, "amount_subtotal": 1040.0}
        self.assertEqual(self.wrong(elsewhere, raw=raw), ["vessel_flight", "port_of_discharge", "grand_total_amount", "total_items_amount"])
        self.assertEqual(self.wrong(elsewhere, FILLED, raw=raw), [], "no field is wrong; the own ones are empty")

    def test_a_field_that_only_invoices_have_may_say_it_too(self):
        """The app keeps the freight of an invoice twice, as every paper's and as the invoice's own. The second, right as it was, counted as made up."""
        raw = {"metadata": {"invoice_number": "CI-1"}, "summary": {"freight_charge": 450.0, "insurance": 50.0}}
        full = {"doc_number": "CI-1", "freight_amount": 450.0, "freight_charge": 450.0, "insurance_amount": 50.0, "insurance": 50.0}
        self.assertEqual((self.wrong(full, raw=raw), self.wrong(full, FILLED, raw=raw)), ([], []))
        self.assertEqual(self.wrong({"doc_number": "CI-1", "freight_charge": 450.0, "insurance": 50.0}, raw=raw), ["freight_charge", "insurance"], "the field that every paper has is asked for")

    def test_the_insurer_and_the_insured_are_not_exchanged(self):
        """The two companies of eleven policies could change places and no check noticed: both names stood among the parties."""
        carrier, insurer = self.SAVED["other_parties"]
        rows = [carrier | {"party_role": "Transporteur"}, insurer]
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": rows}), [])
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": [rows[0] | {"party_role": "Assureur"}, rows[1] | {"party_role": "Transporteur"}]}), ["carrier name", "insurer name"])
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": [rows[0] | {"party_role": "Carrier"}, rows[1] | {"party_role": ""}]}), [], "the app's own word for a role, or none")

    def test_a_code_is_right_if_the_paper_prints_the_thing(self):
        raw = lambda count: {"metadata": {"invoice_number": "CI-1"}, "cargo": {"number_of_packages": count}}  # noqa: E731
        for count, number, wrong in (("40 cartons", 40, []), ("20 Paletten", 20, ["number_of_packages word"])):
            self.assertEqual(self.wrong({"doc_number": "CI-1", "package_count": number, "package_unit": "CTN"}, raw=raw(count)), wrong)
        told = count_papers.printed(raw("20 Paletten"))
        self.assertFalse(count_papers.belongs("package_unit", "CTN", told, None, set(), same))
        self.assertTrue(count_papers.belongs("package_unit", "Paletten", told, None, set(), same))

    def test_the_fields_that_a_form_adds_are_checks_of_their_own(self):
        """The criterion of origin and the premium of a policy shared one check with everything unknown, and that was wrong already on seventeen papers."""
        with tempfile.TemporaryDirectory() as room:
            (file := Path(room) / "crates/logis-bias/src/bias.json").parent.mkdir(parents=True)
            file.write_text('{"trade_schema": {"base": {"header": {"doc_number": "d"}}, "overlay": {"CO": {"origin": {"origin_criterion": "o"}}, "IP": {"insurance": {"premium": "p"}, "header": {"doc_number": "d"}}}}}', encoding="utf-8")
            self.assertEqual(count_papers.listed_fields(Path(room)), ["doc_number", "origin_criterion", "premium"])

    def test_a_number_is_read_as_its_country_writes_it(self):
        self.assertEqual(count_papers.numbers("3.730,5 kg"), {3730.5})
        self.assertEqual(count_papers.numbers("1 702,80 EUR"), {1702.8})
        self.assertEqual(count_papers.numbers("1.234"), {1.234, 1234.0})

    def test_one_paper_may_be_tied_to_another(self):
        self.assertEqual(self.wrong(self.SAVED | {"reference_bl": "BL-7"}, FILLED, known={"BL-7"}), [])
        self.assertEqual(self.wrong(self.SAVED | {"reference_bl": "BL-8"}, FILLED, known={"BL-7"}), ["anything else"])

    def test_a_paper_that_is_not_there_is_wrong_in_everything(self):
        for data in (None, self.SAVED | {"ledger": "placeholder"}):
            found = self.count(data)[0]
            self.assertEqual([any(checks.values()) for checks in found.values()], [False] * 3)

    def test_a_wrong_number_is_one_wrong_check(self):
        """A paper saved under the number of its container counted nothing for either program, so the flight in the place of the invoice and its repair were the same."""
        self.assertEqual(self.wrong(self.SAVED | {"doc_number": "CI-2"}), ["invoice_number"])

    def test_the_roles_of_the_other_parties_are_judged(self):
        """With "Warehouse Operator" as the role of every row the answers had more right checks than the real ones."""
        rows = self.SAVED["other_parties"]
        made_up = self.SAVED | {"other_parties": [row | {"party_role": "Warehouse Operator"} for row in rows]}
        self.assertEqual((self.wrong(made_up), self.wrong(made_up, FILLED)), (["carrier name", "insurer name"], ["party_role"]))
        shipper = {"party_role": "Transporteur", "party_name": "Tanneurs du Sud", "party_address": "9 Quai Nord, Lyon"}
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": [*rows, shipper]}, FILLED), ["party_role"], "the shipper is not the carrier")
        self.assertEqual(self.wrong(self.SAVED | {"other_parties": [*rows, shipper | {"party_role": "Exportateur", "party_address": "Lyon"}]}, FILLED), ["party_address"], "a town out of it is not the address")

    def test_one_heading_may_stand_inside_the_other(self):
        """The insured of a policy counted as right with the role of the insurer in five languages."""
        headings = {"insured": "Asegurado", "insurer": "Aseguradora", "shipper": "Remitente / Exportador"}
        self.assertFalse(count_papers.plays("Asegurado", "insurer", headings))
        self.assertFalse(count_papers.plays("Aseguradora", "insured", headings))
        for role, who in (("Aseguradora", "insurer"), ("Exportador", "shipper"), ("Shipper", "shipper"), ("", "insured")):
            self.assertTrue(count_papers.plays(role, who, headings), (role, who))

    def test_a_row_with_a_garbled_name_is_known_by_its_address(self):
        row = {"party_name": "Lloyd Mritme", "party_address": "1 Quai Sud, Marseille", "party_role": "Assureur"}
        told = [count_papers.Printed("carrier name", None, "Lloyd Maritime", {"party_name"}, who="carrier"), count_papers.Printed("carrier address", None, "1 Quai Sud, Marseille", {"party_address"}, who="carrier")]
        self.assertEqual(count_papers.wrong_rows(told, {"other_parties": [row]}, {"carrier": "Transporteur", "insurer": "Assureur"}, same), [("party_role", "Assureur")])

    def test_a_line_does_not_borrow_from_the_other(self):
        """The app writes its lines twice. A unit that one of them lost was found in the second copy of the other."""
        a, b = self.ROWS
        lost = [{name: value for name, value in a.items() if name != "unit"}, b]
        self.assertEqual(self.wrong(self.SAVED | {"line_items": lost, "items": lost}), ["quantity word of line 1"])

    def test_a_country_is_that_of_its_side(self):
        raw = self.INVOICE | {"parties": {"shipper": {"name": "Tanneurs du Sud", "address": "9 Quai Nord, Lyon, France"}, "consignee": {"name": "Elm", "address": "5 Elm St, Busan, Korea"}}}
        told = count_papers.printed(raw)
        found = {(field, country): count_papers.belongs(field, country, told, None, set(), same) for field in ("country_of_export", "country_of_destination") for country in ("France", "Korea")}
        self.assertEqual([where for where, ok in found.items() if ok], [("country_of_export", "France"), ("country_of_destination", "Korea")])

    def test_a_sign_in_front_that_nobody_printed_is_wrong(self):
        self.assertEqual([count_papers.is_one(told, saved, lambda a, b: count_papers._letters(a) == count_papers._letters(b)) for told, saved in (("Oak Ltd.", ": Oak Ltd."), ("Oak Ltd.", "OAK LTD"), ("(주)한빛", "(주)한빛"), ("(주)한빛", "주한빛"))],
                         [False, True, True, True])


if __name__ == "__main__":
    unittest.main()
