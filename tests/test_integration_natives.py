"""Every engine function that a script of the mod calls exists in the simulated game. A rehearsal alone would only
notice those that it happens to reach. The mod's own scripts need the Creation Kit, the invented ones do not."""

import unittest

from integration import rehearse
from integration.branch_plugin import SCRIPTS
from integration.fake_people import CLASSES
from integration.pex import Property, Variable
from integration.vm import STATE_EVENTS, Program
from tests.test_integration_compile import creation_kit
from tests.test_integration_fake_game import engine_functions
from tests.test_integration_vm import function, script


def called(scripts):
    """What these compiled scripts call that none of them has: {(type, function): names of the functions that do so}.

    The names are in lower case. Reading a property counts as get_ and its name, and writing it as set_.
    """
    program, found = Program(scripts), {}
    for routine in program.routines.values():
        fields = {name: kind for name, (_, kind) in program.fields[routine.script].items()}
        kinds = {**fields, **routine.types, "self": routine.script}
        for op, args in routine.code:
            if op == "callstatic":
                kind, name = args[0].lower(), args[1].lower()
            elif op == "callparent":
                kind, name = program.scripts[routine.script].parent.lower(), args[0].lower()
            elif op in ("callmethod", "propget", "propset"):
                kind, name = kinds[args[1].lower()], args[0].lower()
            else:
                continue
            has = program.has_property if op.startswith("prop") else program.handles
            if kind in program.scripts:
                if has(kind, name) or name in STATE_EVENTS:  # Every engine type has an empty one of these
                    continue
                kind = program.root(kind)
            name = f"{op[4:]}_{name}" if op.startswith("prop") else name
            found.setdefault((kind, name), set()).add(routine.name)
    return found


def missing(scripts):
    """Those of them that the simulated game lacks, as {"type.function": names}."""
    known = {cls.__name__.lower(): {name.lower() for name in engine_functions(cls)} for cls in CLASSES}
    return {f"{kind}.{name}": users for (kind, name), users in called(scripts).items()
            if name not in known.get(kind, ())}


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(creation_kit(), "needs the Creation Kit's compiler and script sources")
    def test_every_engine_function_that_the_mod_calls_is_there(self):
        scripts = rehearse.compiled(SCRIPTS).values()
        self.assertEqual(missing(scripts), {})
        self.assertGreater(len(called(scripts)), 50)

    def test_calls_are_found_wherever_they_are(self):
        shop = script(
            "Shop",
            function("Function Open(Actor who)", """
                callmethod Greet self ::NoneVar who
                callmethod GotoState self ::NoneVar "Shut"
                callmethod Dance who ::NoneVar
                callmethod IsRunning self open
                callmethod Ring self ::NoneVar""", "Bool open"),
            function("Function Greet(Actor who)", "callstatic Game GetPlayer who\ncallstatic Game Dream ::NoneVar"),
            fields=[Variable("::Price_var", "GlobalVariable"), Variable("::Sign_var", "Weather")],
            properties=[Property("Price", "GlobalVariable", "::Price_var"),
                        Property("Sign", "Weather", getter=function("Weather Function Sign()", """
                            callmethod ForceActive ::Sign_var ::NoneVar
                            return ::Sign_var"""), writable=False)],
            Shut=[function("Function Greet(Actor who)", """
                propget Price self price
                propget Value price value
                propset Colour price value""", "GlobalVariable price, Float value")])
        stall = script("Stall", function("Function Greet(Actor who)", """
            callparent Greet ::NoneVar who
            callmethod Open other ::NoneVar who
            callmethod Register other ::NoneVar""", "Shop other"), parent="Shop")
        self.assertEqual(set(called([shop, stall])), {
            ("actor", "dance"), ("quest", "isrunning"), ("quest", "ring"), ("quest", "register"),
            ("game", "getplayer"), ("game", "dream"), ("weather", "forceactive"), ("globalvariable", "get_value"),
            ("globalvariable", "set_colour")})
        self.assertEqual(missing([shop, stall]), {
            "actor.dance": {"Shop.Open"}, "quest.ring": {"Shop.Open"}, "quest.register": {"Stall.Greet"},
            "game.dream": {"Shop.Greet"}, "weather.forceactive": {"Shop.Sign.get"},
            "globalvariable.set_colour": {"Shop.shut.Greet"}})


if __name__ == "__main__":
    unittest.main()
