"""The simulated game with Skyrim's order of turns, to see how long scripts keep one another waiting.

Read in SkyrimSE.exe 1.7.104, which locks a script for one thread at a time:

  1414B0220   what the main thread does in every picture. First the messages (1414BB630): calls and answers that the
              picture before has left, and whoever has waited long enough, in this order. Then the list of those who were
              locked out (1414BB8B0), first come, first served
  1414BA380   a call. It unlocks the script that it leaves and locks the one that it enters, unless both are the same
              object. So a function of the engine that a script calls on itself keeps it locked
  1414BAE50   an answer, which locks the script that it comes back to
  1414CE660   runs a thread, 100 instructions at most. After the main thread's turn and once more later in the picture
              everybody who has got in runs. Whoever is stopped by the count keeps the script locked

Whoever the main thread lets into a script keeps it until their instructions run, which is later in the same picture. So
of all who wait for one script, or come back to it, only one gets in with each picture. A picture takes 16 milliseconds,
and whoever looks ten times a second whether a script is free comes back with every eighth. Eight of them fill it, because
they are asked before the list. Somebody at work in there who comes back from the engine while another one is inside goes
to the end of that list and stays outside until one of the eight gives up. FakeGame lets everybody in at once.
fabric/sliced.py knows the hundred instructions, but not this.
"""

from .fake_game import FakeGame
from .vm import Fault, Instance

SLICE = 100  # Instructions
ROUNDS = 2  # In every picture
CALL, WOKEN, LOCKED_OUT = range(3)  # The order in which the main thread asks


class Turns(FakeGame):
    """While frame, the seconds from one picture to the next, is 0, this is the usual game."""

    count = 0  # Of those who have begun to wait for the main thread

    def _outside(self, thread, rank):
        """It waits for the main thread, behind all who have waited longer for the same."""
        self.count += 1
        thread.rank, thread.place, thread.inside = rank, self.count, False

    def _later(self, rounds=1):
        """The next picture, or the next round of instructions in this one."""
        length = self.frame / rounds
        return "real", (self.clocks["real"] // length + 1) * length

    def _needs(self, thread):
        """The script that it has to lock before it can go on, or None."""
        target = thread.call.target if thread.call else thread.frames[-1].instance if thread.frames else None
        return target if isinstance(target, Instance) else None

    def _lock(self, thread, script):
        if script is not None and getattr(script, "holder", None) not in (None, thread):
            return False
        if script is not None:
            script.holder = thread
        return True

    def _unlock(self, thread, script):
        if script is not None and getattr(script, "holder", None) is thread:
            script.holder = None

    def _admit(self, threads):
        """The main thread's part of a picture."""
        for thread in sorted(threads, key=lambda one: (one.rank, one.place)):
            if self._lock(thread, self._needs(thread)):
                thread.inside, thread.left = True, SLICE
            else:
                if thread.rank != LOCKED_OUT:
                    self._outside(thread, LOCKED_OUT)
                thread.wake = self._later()

    def turn(self, favourite=None):
        if not self.frame:
            return super().turn(favourite)
        self.wake()
        ready = [thread for thread in self.threads if not thread.wake]
        for thread in ready:
            if not hasattr(thread, "rank"):  # It has only just begun
                self._outside(thread, WOKEN)
        outside = [thread for thread in ready if not thread.inside]
        if outside and self.clocks["real"] % self.frame:  # Between two pictures nobody gets in
            for thread in outside:
                thread.wake = self._later()
        elif outside:
            self._admit(outside)
        inside = [thread for thread in ready if thread.inside]
        if inside:
            self.step(inside[0])
        return bool(ready)

    def step(self, thread):
        """One round of its instructions, or until it has to wait."""
        if not self.frame:
            return super().step(thread)
        before, self.running = self.running, thread
        try:
            while not thread.done and not thread.wake:
                if thread.call or thread.answer:
                    self._cross(thread)
                    continue
                self._execute(thread)
                thread.left -= 1
                if not thread.left and not thread.done:
                    thread.left, thread.wake = SLICE, self._later(ROUNDS)
        except ValueError as error:
            names = [frame.routine.name for frame in reversed(thread.frames)] or [thread.label]
            pc = thread.frames[-1].pc if thread.frames else 0
            self.end(thread)
            raise Fault(*names[0].split(".", 1), pc, str(error), names[1:]) from error
        finally:
            self.running = before
        if not thread.done:
            thread.points, thread.steps = thread.points + 1, 0
            action = thread.interrupts.pop(thread.points, None)
            if action:
                action(self)

    def _cross(self, thread):
        """A call that leaves its script, or an answer that comes back."""
        script, caller = self._needs(thread), thread.frames[-1].instance if thread.frames else None
        if thread.call and script is not caller:
            self._unlock(thread, caller)
        if not self._lock(thread, script):
            self._outside(thread, CALL)
            thread.wake = self._later()
        elif thread.call:
            call, thread.call = thread.call, None
            frames = len(thread.frames)
            self._enter(thread, call, bool(frames))
            if script is not caller and len(thread.frames) == frames:  # A property without code was read or written
                self._unlock(thread, script)
        else:
            (value,), thread.answer = thread.answer, None
            self._receive(thread, value)

    def _ask(self, thread, call):
        value = super()._ask(thread, call)
        if thread.wake and self.frame:  # With the next picture the main thread does it, or begins to wait
            clock, moment = thread.wake
            self._outside(thread, CALL if clock == "real" and moment <= self.clocks["real"] + self.frame else WOKEN)
            if clock == "real":
                thread.wake = clock, max(self._later()[1], moment // self.frame * self.frame)
        return value

    def _leave(self, thread, value):
        frame = thread.frames[-1]
        super()._leave(thread, value)
        if frame.outside or not thread.frames:
            self._unlock(thread, frame.instance)

    def end(self, thread, result=None):
        if thread.frames:
            self._unlock(thread, thread.frames[-1].instance)
        super().end(thread, result)
