"""The simulated game with the engine's real speed limit for scripts.

Read in SkyrimSE.exe 1.7.104 (a look into the program, see docs/STATUS.md):
  1414CE660  runs one thread. It counts instructions and stops at 64h = 100 (1414CF114), puts the thread back
             into the list at VM+8260 and returns.
  1414B0890  takes that list once and runs every thread in it once. No time budget is asked in there.
  1420B4E70  the job "VM update" of every frame (1406E57D0): works off calls, then hands every waiting thread to the
             worker threads for one slice (1414BB1C0)
  1420B5120  the job "Post process" of the same frame (1406E6050): one more slice for every waiting thread
So a thread does at most 2 x 100 instructions in a frame, however fast the PC is. A call that has to wait for the
main thread is worked off by the next "VM update", so it costs the rest of the frame. Threads side by side each get
their own slices.

Use:  from sliced import game_module, Sliced ; patches integration.rehearse so that it builds Sliced games.
"""
import sys, collections
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
from integration import rehearse, vm, fake_game, compile as compiler, pex  # noqa: E402



class Sliced(fake_game.FakeGame):
    slice = 100

    def __init__(self, *args, slice=100, rounds=2, **options):
        super().__init__(*args, **options)
        self.rounds = rounds
        self.slice = slice
        self.count = collections.Counter()  # instructions, slices, waits and by routine
        self.holds = {}  # id(instance): the thread that stopped inside it in the middle of its work

    def step(self, thread):
        before, self.running = self.running, thread
        for key, holder in list(self.holds.items()):
            if holder is thread:
                del self.holds[key]
        if not hasattr(thread, "used"):
            thread.used = 0
        try:
            if thread.call:
                call, thread.call = thread.call, None
                self._enter(thread, call, bool(thread.frames))
            elif thread.answer:
                (value,), thread.answer = thread.answer, None
                self._receive(thread, value)
            while thread.frames and not thread.call and not thread.answer and not thread.wake:
                self._execute(thread)
                thread.used += 1
                self.count["instructions"] += 1
                if thread.used >= self.slice and self.frame:
                    thread.used = 0
                    if thread.frames and not thread.call and not thread.answer:
                        self.count["full slices"] += 1
                        thread.wake = "real", self.next_round(self.frame / self.rounds)
                        if thread.frames[-1].instance:
                            self.holds[id(thread.frames[-1].instance)] = thread
        except ValueError as error:
            names = [frame.routine.name for frame in reversed(thread.frames)] or [thread.label]
            pc = thread.frames[-1].pc if thread.frames else 0
            self.end(thread)
            raise vm.Fault(*names[0].split(".", 1), pc, str(error), names[1:]) from error
        finally:
            self.running = before
        if not thread.done:
            thread.points, thread.steps = thread.points + 1, 0
            action = thread.interrupts.pop(thread.points, None)
            if action:
                action(self)

    def next_round(self, length, earliest=0):
        """The first beginning of a round of this length after now, and not before earliest."""
        now = self.clocks["real"]
        return max((now // length + 1) * length, -(-Fraction(earliest) // length) * length)

    def _ask(self, thread, call):
        value = super()._ask(thread, call)
        if thread.wake:
            thread.used = 0
            clock, moment = thread.wake
            if clock == "real" and self.frame:
                thread.wake = clock, self.next_round(self.frame, moment - self.frame)
            self.count["waits"] += 1
            self.count["wait " + call.name] += 1
        return value

    def barred(self, thread):
        target = thread.call.target if thread.call else thread.frames[-1].instance if thread.frames else None
        holder = self.holds.get(id(target))
        return holder is not None and holder is not thread

    def turn(self, favourite=None):
        self.wake()
        ready = [thread for thread in self.threads if not thread.wake and not self.barred(thread)]
        if not ready:
            return False
        if self.chooser:
            favourite = self.chooser.choice(ready)
        self.step(favourite if favourite in ready else ready[0])
        return True


rehearse.FakeGame = Sliced
