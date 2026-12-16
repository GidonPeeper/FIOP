"""One company under two listings is one holding (instruments.company_groups)."""

import unittest

from backend.instruments import company_groups, company_name


def row(isin, name, ticker="", value=100.0, quantity=1.0):
    return {"isin": isin, "name": name, "ticker": ticker, "value_eur": value, "quantity": quantity}


def names(groups):
    return sorted(sorted(r["name"] for r, _ in g) for g in groups)


class CompanyNameTest(unittest.TestCase):
    def test_listing_and_legal_words_are_dropped(self):
        for n in ("ADR ON ASML HOLDING N.V.", "ASML Holding", "Asml Holding Nv", "ASML Holding (ADR)"):
            self.assertEqual(company_name(n), "asml")

    def test_share_classes_stay_apart(self):
        self.assertNotEqual(company_name("Alphabet Inc Class A"), company_name("Alphabet Inc Class C"))

    def test_funds_are_not_matched_by_name(self):
        self.assertIsNone(company_name("Vanguard FTSE All-World UCITS ETF"))
        self.assertIsNone(company_name("iShares Core S&P 500 (Acc)"))


class CompanyGroupsTest(unittest.TestCase):
    def test_same_isin_is_one_group(self):
        g = company_groups([row("NL0000000001", "Aaa NV"), row("NL0000000001", "AAA")])
        self.assertEqual(len(g), 1)

    def test_known_listings_join_with_their_share_ratio(self):
        # 10 LVMH ADRs (5 ADRs = 1 share) next to 3 Paris shares: 3 + 10 x 0.2 = 5 shares
        rows = [row("US5024413065", "LVMH (ADR)", "LVMUY", value=500, quantity=10),
                row("FR0000121014", "Lvmh Moet Hennessy Louis Vuitton", "MC.PA", value=200, quantity=3)]
        [g] = company_groups(rows)
        self.assertEqual(g[0][0]["ticker"], "MC.PA")   # the main listing leads, though smaller
        self.assertEqual(sum(r["quantity"] * k for r, k in g), 5.0)

    def test_an_adr_held_alone_keeps_its_own_quantity(self):
        [g] = company_groups([row("US5024413065", "LVMH (ADR)", "LVMUY", quantity=10)])
        self.assertEqual(g[0][1], 1.0)

    def test_other_listings_join_by_company_name(self):
        rows = [row("US0000000002", "Shopify Inc", "SHOP"), row("CA82509L1076", "SHOPIFY INC.", "SHOP.TO")]
        self.assertEqual(len(company_groups(rows)), 1)

    def test_different_companies_and_funds_stay_apart(self):
        rows = [row("US02079K3059", "Alphabet Inc Class A"), row("US02079K1079", "Alphabet Inc Class C"),
                row("IE00B3RBWM25", "Vanguard FTSE All-World UCITS ETF (Dist)"),
                row("IE00BK5BQT80", "Vanguard FTSE All-World UCITS ETF (Acc)"),
                row("US0378331005", "Apple Inc")]
        self.assertEqual(len(company_groups(rows)), 5)


if __name__ == "__main__":
    unittest.main()
