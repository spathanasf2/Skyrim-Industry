"""Invented inventory paths. No game installation needed."""

import unittest
from struct import pack

from loot import analyze
from records import Record


def record(form, kind, name, fields=None):
    return Record(f"Skyrim.esm:{form:08X}", kind, "Skyrim.esm", (),
                  {b"EDID": [name.encode() + b"\0"], **(fields or {})})


def inventory(form, *items, name="TestUrn", kind=b"CONT"):
    return record(form, kind, name, {
        b"COCT": [pack("<I", len(items))],
        b"CNTO": [pack("<Ii", item, count) for item, count in items],
    })


def loot_list(form, *items, chance=0, flags=3):
    return record(form, b"LVLI", f"TestList{form}", {
        b"LVLD": [bytes([chance])], b"LVLF": [bytes([flags])],
        b"LLCT": [bytes([len(items)])],
        b"LVLO": [pack("<h2xIh2x", level, item, n) for level, item, n in items],
    })


def run_case(*rows):
    gold = record(15, b"MISC", "Gold001")
    return analyze({r.key: r for r in (gold, *rows)})


def actor(form, target, flags=0x0100):
    row = inventory(form, (15, 4), kind=b"NPC_")
    row.fields[b"ACBS"] = [pack("<18xH4x", flags)]
    row.fields[b"TPLT"] = [pack("<I", target)]
    return row


class LootTests(unittest.TestCase):
    def test_nested_fixed_lists_and_direct_stacks(self):
        rows = (inventory(1, (15, 3), (2, 2)), loot_list(2, (1, 3, 4)),
                loot_list(3, (1, 15, 5), (1, 15, 2), flags=4))
        result = run_case(*rows)
        self.assertEqual(result, run_case(*reversed(rows)))
        self.assertEqual(result["jar_urn_examples"][0]["fixed_coins"], 3 + 2 * 4 * 7)
        self.assertEqual(result["containers"]["any_gold"], 1)
        self.assertEqual(result["containers"]["conditional"], 0)

    def test_choice_chance_level_and_global_keep_only_the_fixed_subtotal(self):
        global_list = loot_list(3, (1, 15, 7), chance=100)
        global_list.fields[b"LVLG"] = [pack("<I", 9)]
        for child in (loot_list(3, (1, 15, 7), (1, 15, 9)),
                      loot_list(3, (1, 15, 7), chance=30),
                      loot_list(3, (2, 15, 7)),
                      global_list):
            result = run_case(inventory(1, (15, 2), (2, 1)), loot_list(2, (1, 3, 1)),
                              child, record(9, b"GLOB", "TestChance"))
            self.assertEqual(result["jar_urn_examples"][0]["fixed_coins"], 2)
            self.assertEqual(result["containers"]["conditional"], 1)
            self.assertEqual(result["containers"]["unresolved"], 0)

    def test_rows_and_trace_retain_source_and_conditional_branch(self):
        jar = inventory(0x1CD65, (2, 1))
        branch = loot_list(2, (1, 3, 1), (1, 4, 1), chance=37)
        coins = loot_list(3, (1, 15, 11), (1, 15, 13))
        result = run_case(jar, branch, coins, record(4, b"MISC", "TestStone"))
        self.assertEqual([row["key"] for row in result["rows"]], [branch.key, coins.key, jar.key])
        self.assertEqual(result["rows"][-1]["gold_lists"], [branch.key])
        self.assertEqual(result["rows"][-1]["status"], "variable")
        self.assertIsNone(result["rows"][-1]["configured_coins"])
        first, second = result["urn_trace"]
        self.assertEqual(first["chance_none_field"], 37)
        self.assertEqual(first["other_choices"], ["TestList3", "TestStone"])
        self.assertEqual(second["gold_entry_counts"], [11, 13])
        self.assertEqual(second["source"], coins.source)

    def test_no_item_and_empty_inventory_have_no_path(self):
        result = run_case(inventory(1, (2, 1)), loot_list(2, (1, 15, 1), chance=100),
                          inventory(3), record(4, b"CONT", "Unstocked"))
        self.assertEqual(result["containers"]["no_path"], 3)
        self.assertEqual(result["containers"]["any_gold"], 0)

    def test_jar_hints_exclude_similar_words_and_include_model_matches(self):
        jar = inventory(1, name="Puzzle")
        jar.fields[b"MODL"] = [b"Clutter\\TestJar01.nif\0"]
        result = run_case(jar, inventory(2, name="JarlChest"), inventory(3, name="BurntWood"),
                          inventory(4, name="FilnjarChest"), inventory(5, name="TinyUrnEmpty"))
        self.assertEqual(result["jar_urn"]["templates"], 2)
        self.assertEqual(result["other_containers"]["templates"], 3)

    def test_cycle_does_not_hide_gold_or_turn_into_a_known_empty_result(self):
        result = run_case(inventory(1, (2, 1)), inventory(4, (3, 1)),
                          loot_list(2, (1, 3, 1), (1, 15, 5)), loot_list(3, (1, 2, 1)))
        self.assertEqual(result["containers"]["issues"], {"cycle": 2})
        self.assertEqual(result["containers"]["conditional"], 2)
        self.assertEqual(result["containers"]["no_path"], 0)

    def test_unsupported_and_missing_inputs_stay_unknown(self):
        malformed = loot_list(2, (1, 15, 1))
        malformed.fields[b"LVLO"] = [b"short"]
        result = run_case(inventory(1, (2, 1)), malformed, inventory(3, (777, 1)),
                          inventory(4, (15, -3)), inventory(5, (6, 1)),
                          loot_list(6, (1, 15, 1), flags=128))
        self.assertEqual(result["containers"]["unresolved"], 4)
        self.assertEqual(result["containers"]["no_path"], 0)
        self.assertEqual(result["containers"]["any_gold"], 0)

    def test_npc_template_without_inventory_flag_keeps_own_coins(self):
        result = run_case(actor(1, 99, flags=0x00FF))
        self.assertEqual(result["npcs"]["direct"], 1)
        self.assertEqual(result["npcs"]["issues"], {})
        self.assertEqual(result["npcs"]["inherited"], 0)
        self.assertEqual(result["rows"][0]["inventory_source"], result["rows"][0]["key"])
        self.assertEqual(result["containers"]["templates"], 0)

    def test_inventory_chain_uses_winning_source_and_each_records_master_table(self):
        middle = actor(2, 0x01000003)
        middle.source = "Patch.esp"
        middle.masters = ("Skyrim.esm", "Supply.esm")
        source = inventory(3, (15, 7), (4, 1), kind=b"NPC_")
        source.key = "Supply.esm:00000003"
        source.source = "Supply.esm"
        source.masters = ("Skyrim.esm",)
        result = run_case(actor(1, 2), middle, source, loot_list(4, (1, 15, 10)))
        self.assertEqual(result["npcs"]["inherited"], 2)
        for row in result["rows"]:
            if row["kind"] == "NPC_":
                self.assertEqual(row["inventory_source"], source.key)
                self.assertEqual((row["direct"], row["fixed_list"]), (7, 10))

    def test_unresolved_inheritance_never_uses_local_inventory_as_fallback(self):
        missing_flags = actor(1, 2)
        del missing_flags.fields[b"ACBS"]
        malformed = actor(3, 2)
        malformed.fields[b"TPLT"] = [b"abc"]
        no_target = actor(4, 2)
        del no_target.fields[b"TPLT"]
        result = run_case(missing_flags, malformed, no_target, actor(5, 99),
                          actor(6, 7), actor(7, 6), actor(8, 9), actor(9, 2),
                          record(2, b"LVLN", "TestLeveledActor"))
        self.assertEqual(result["npcs"]["issues"], {
            "npc_template_flags": 1, "malformed_npc_template": 1,
            "missing_npc_template": 2, "npc_template_cycle": 2, "leveled_npc_template": 2,
        })
        self.assertEqual(result["npcs"]["any_gold"], 0)
        self.assertEqual(result["npcs"]["no_path"], 0)
        self.assertTrue(all(row["inventory_source"] is None for row in result["rows"]))
        self.assertTrue(all(row["configured_coins"] is None for row in result["rows"]))

    def test_currency_identity_check(self):
        with self.assertRaises(ValueError):
            run_case(record(15, b"MISC", "Counterfeit"))
