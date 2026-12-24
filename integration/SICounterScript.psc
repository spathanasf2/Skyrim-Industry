Scriptname SICounterScript extends Quest

; One account per test save. Never rebuild the claim from the inventory.
ObjectReference vault
Bool vaultCreated = False
Int claim = 0
Float postedDay = -1.0
Bool busy = False
Bool halted = False

; Explicit console hook. No OnInit work, update loop or external state.
Function OpenCounter()
    If busy
        Debug.Notification("The counter is busy.")
        Return
    EndIf
    busy = True

    Actor customer = Game.GetPlayer()
    MiscObject gold = Game.GetForm(0x0000000F) as MiscObject
    Container vaultType = Game.GetFormFromFile(0x00000801, "SICounter.esp") as Container
    Message menu = Game.GetFormFromFile(0x00000802, "SICounter.esp") as Message
    If !IsRunning() || !customer || !gold || !vaultType || !menu
        Debug.MessageBox("Counter unavailable. Check SICounter.esp and start the SICounter quest.")
        busy = False
        Return
    EndIf

    ; A single persistent, initially disabled container. Never replace a lost vault.
    If !vaultCreated
        vaultCreated = True
        vault = customer.PlaceAtMe(vaultType, 1, True, True)
    EndIf
    If !vault || vault.GetBaseObject() != vaultType || !vault.IsDisabled()
        halted = True
        Debug.MessageBox("Vault unavailable. Reload a known good test save. Claim " + claim)
        busy = False
        Return
    EndIf

    Int purse = customer.GetItemCount(gold)
    Int reserve = vault.GetItemCount(gold)
    String result = "No transfer."
    If halted || reserve != claim || (claim != 0 && claim != 100) || purse < 0
        halted = True
    Else
        ObjectReference openedVault = vault
        Int choice = menu.Show(purse, reserve, claim, Utility.GetCurrentGameTime())
        ; The quest or the vault can change while Show is suspended. Do not
        ; query a missing reference or move money after losing that context.
        If !IsRunning() || !vault || vault != openedVault || vault.GetBaseObject() != vaultType || !vault.IsDisabled()
            halted = True
            Debug.MessageBox("Counter halted. Quest or vault changed. Reload a known good test save. Claim " + claim)
            busy = False
            Return
        EndIf
        If choice == 0 && claim != 0
            result = "This test account already holds a deposit."
        ElseIf choice == 0 && purse < 100
            result = "You need 100 septims to deposit."
        ElseIf choice == 1 && claim != 100
            result = "No deposit to withdraw."
        ElseIf choice == 1 && purse > 2147483547
            result = "The withdrawal would overflow your purse."
        ElseIf choice == 0 || choice == 1
            ; Re-read after the menu. RemoveItem transfers to its destination in
            ; one engine call. It has no success result, so verify both holdings.
            If customer.GetItemCount(gold) != purse || vault.GetItemCount(gold) != reserve
                result = "Inventory changed. Open the counter again."
            Else
                Int intoVault = 100
                If choice == 0
                    customer.RemoveItem(gold, 100, True, vault)
                    result = "Deposited 100 septims."
                Else
                    intoVault = -100
                    vault.RemoveItem(gold, 100, True, customer)
                    result = "Withdrew 100 septims."
                EndIf
                If customer.GetItemCount(gold) == purse - intoVault && vault.GetItemCount(gold) == reserve + intoVault
                    claim += intoVault
                    postedDay = Utility.GetCurrentGameTime()
                Else
                    halted = True
                EndIf
            EndIf
        EndIf
    EndIf

    If halted
        result = "Counter halted. Check both holdings and reload a known good test save."
    EndIf
    result += "\nPurse " + customer.GetItemCount(gold) + "    Vault " + vault.GetItemCount(gold) + "    Claim " + claim
    result += "\nGame day " + Utility.GetCurrentGameTime()
    If postedDay >= 0.0
        result += "\nLast transfer on day " + postedDay
    EndIf
    Debug.MessageBox(result)
    busy = False
EndFunction
