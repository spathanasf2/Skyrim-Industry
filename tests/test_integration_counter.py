"""Optional smoke test of compiled OpenCounter control flow with synthetic inventories.

This only models the instructions used here. The engine still has to verify the
menus, persistence of the disabled reference and actual transfer semantics.
"""

import operator
import unittest

from integration.build_counter import Identifier, OUTPUT, validate_pex


@unittest.skipUnless(OUTPUT.is_file(), "optional local counter build required")
class CompiledCounterTests(unittest.TestCase):
    def setUp(self):
        self.fields, self.code = validate_pex(OUTPUT.read_bytes())
        self.money = {"player": 251, "chest": 0}
        self.day = 1.25
        self.transfers = []
        self.debit = self.credit = True
        self.on_menu = None
        self.notifications = []
        self.responses = {"GetPlayer": "player", "IsRunning": True, "IsDisabled": True,
                          "GetBaseObject": "box", "MessageBox": None}

    def native(self, target, name, args):
        if name == "GetForm":
            self.assertEqual(args, [15])
            return "gold"
        if name == "GetFormFromFile":
            self.assertEqual(args[1], "SICounter.esp")
            return {0x801: "box", 0x802: "menu"}[args[0]]
        if name == "PlaceAtMe":
            self.assertEqual(args, ["box", 1, True, True])
            self.assertIsNone(self.fields["vault"])
            return "chest"
        if name == "GetItemCount":
            self.assertEqual(args, ["gold"])
            return self.money[target]
        if name == "Show":
            self.assertEqual(target, "menu")
            self.assertEqual(args[:4], [*self.money.values(), self.fields["claim"], self.day])
            choice = self.choice
            if self.on_menu:
                callback, self.on_menu = self.on_menu, None
                callback()
            return choice
        if name == "RemoveItem":
            self.assertEqual(args[:3], ["gold", 100, True])
            self.transfers.append((target, args[3]))
            if self.debit:
                self.money[target] -= 100
            if self.credit:
                self.money[args[3]] += 100
            return None
        if name == "Notification":
            self.notifications.append(args[0])
            return None
        if name == "GetCurrentGameTime":
            return self.day
        if name in ("GetBaseObject", "IsDisabled"):
            self.assertEqual(target, "chest")
        return self.responses[name]

    def activate(self, choice):
        self.choice = choice
        # Nested activations see the same quest fields, but independent locals.
        registers = {"self": "quest"}

        def read(arg):
            if not isinstance(arg, Identifier):
                return arg
            return self.fields[arg] if arg in self.fields else registers[arg]

        # CAST only sees valid forms here. Numeric arguments compare by value.
        operations = {1: operator.add, 3: operator.sub, 10: operator.not_, 13: lambda x: x,
                      14: lambda x: x, 15: operator.eq, 16: operator.lt, 18: operator.gt,
                      19: operator.ge, 27: lambda a, b: str(a) + str(b)}
        pc = 0
        for _ in range(1000):
            if pc == len(self.code):
                break
            op, args = self.code[pc]
            if op == 26:
                break
            if op == 20 or (op in (21, 22) and bool(read(args[0])) == (op == 21)):
                pc += args[-1]
                continue
            if op in (23, 25):
                target, name = (read(args[1]), args[0]) if op == 23 else args[:2]
                registers[args[2]] = self.native(target, name, list(map(read, args[3:])))
            elif op not in (21, 22):
                dest = self.fields if args[0] in self.fields else registers
                dest[args[0]] = operations[op](*map(read, args[1:]))
            pc += 1
        else:
            self.fail("OpenCounter did not return")
        return (*self.money.values(), self.fields["claim"], self.fields["postedDay"])

    def test_cancel_duplicate_withdrawal_and_earlier_state(self):
        self.assertEqual(self.activate(2), (251, 0, 0, -1))
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))
        paid = self.fields.copy(), self.money.copy(), self.day
        self.day += 3
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))
        self.assertEqual(self.activate(1), (251, 0, 0, 4.25))
        withdrawn = self.fields.copy(), self.money.copy(), self.day
        self.fields, self.money, self.day = paid
        self.assertEqual(self.activate(-1), (151, 100, 100, 1.25))
        self.fields, self.money, self.day = withdrawn
        self.assertEqual(self.activate(1), (251, 0, 0, 4.25))
        self.fields, self.money, self.day = paid
        self.assertEqual(self.activate(-1), (151, 100, 100, 1.25))
        self.assertEqual(self.transfers, [("player", "chest"), ("chest", "player")])

    def test_refuse_short_purse_and_halt_on_failed_postcondition(self):
        self.money["player"] = 99
        self.assertEqual(self.activate(0), (99, 0, 0, -1))
        self.assertEqual(self.transfers, [])
        self.money["player"] = 100
        self.debit = self.credit = False
        self.assertEqual(self.activate(0), (100, 0, 0, -1))
        self.assertTrue(self.fields["halted"])
        self.activate(0)
        self.assertEqual(len(self.transfers), 1)

    def test_reject_damaged_object_even_with_valid_header(self):
        data = OUTPUT.read_bytes()
        with self.assertRaises(ValueError):
            validate_pex(data[:-1500] + bytes(1500))

    def test_damaged_vault_cannot_clear_claim_or_create_coins(self):
        self.activate(0)
        self.money["chest"] = 40
        self.assertEqual(self.activate(1), (151, 40, 100, 1.25))
        self.assertTrue(self.fields["halted"])
        self.assertEqual(self.transfers, [("player", "chest")])

    def test_inventory_changes_during_menu_cancel_each_direction(self):
        self.on_menu = lambda: self.money.update(player=250)
        self.assertEqual(self.activate(0), (250, 0, 0, -1))
        self.assertEqual(self.transfers, [])
        self.assertEqual(self.activate(0), (150, 100, 100, 1.25))
        self.on_menu = lambda: self.money.update(chest=99)
        self.assertEqual(self.activate(1), (150, 99, 100, 1.25))
        self.assertEqual(self.transfers, [("player", "chest")])

    def test_withdrawal_at_signed_integer_boundary(self):
        self.activate(0)
        maximum = 2**31 - 1
        self.money["player"] = maximum - 99
        self.day += 1
        self.assertEqual(self.activate(1), (maximum - 99, 100, 100, 1.25))
        self.money["player"] = maximum - 100
        self.assertEqual(self.activate(1), (maximum, 0, 0, 2.25))
        self.assertEqual(self.transfers, [("player", "chest"), ("chest", "player")])

    def test_stopped_quest_and_missing_vault_cannot_start_or_replace_custody(self):
        self.responses["IsRunning"] = False
        self.assertEqual(self.activate(0), (251, 0, 0, -1))
        self.assertFalse(self.fields["vaultCreated"])
        self.responses["IsRunning"] = True
        self.activate(0)
        self.fields["vault"] = None
        self.assertEqual(self.activate(1), (151, 100, 100, 1.25))
        self.assertIsNone(self.fields["vault"])
        self.assertTrue(self.fields["halted"])
        self.assertFalse(self.fields["busy"])
        self.assertEqual(self.transfers, [("player", "chest")])

    def test_quest_and_vault_must_still_be_valid_when_menu_returns(self):
        self.activate(0)
        paid = self.fields.copy(), self.money.copy(), self.responses.copy()
        for key, changed in (("IsRunning", False), ("IsDisabled", False), ("GetBaseObject", "other"),
                             ("vault", None), ("vault", "another chest")):
            with self.subTest(key=key, changed=changed):
                self.fields, self.money, self.responses = (row.copy() for row in paid)
                target = self.fields if key == "vault" else self.responses
                self.on_menu = lambda: target.update({key: changed})
                self.assertEqual(self.activate(1), (151, 100, 100, 1.25))
                self.assertFalse(self.fields["busy"])
                self.assertTrue(self.fields["halted"])
                self.assertEqual(self.transfers, [("player", "chest")])

    def test_nested_request_sees_busy_and_cannot_post(self):
        self.on_menu = lambda: self.activate(0)
        self.assertEqual(self.activate(2), (251, 0, 0, -1))
        self.assertEqual(len(self.notifications), 1)
        self.assertEqual(self.transfers, [])
        self.assertFalse(self.fields["busy"])
        self.assertEqual(self.activate(0), (151, 100, 100, 1.25))

    def test_one_sided_withdrawal_halts_and_never_retries(self):
        self.activate(0)
        self.day += 1
        self.credit = False  # Simulate a debit with no corresponding delivery.
        self.assertEqual(self.activate(1), (151, 0, 100, 1.25))
        self.assertTrue(self.fields["halted"])
        self.credit = True
        self.money["chest"] = 100  # Even restored backing must not clear the fault.
        self.assertEqual(self.activate(1), (151, 100, 100, 1.25))
        self.assertEqual(self.transfers, [("player", "chest"), ("chest", "player")])
