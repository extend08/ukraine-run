#include "km_game"
#include "km_tram"

// A module timer survives movement, changing camera, and clearing PC actions.
void main()
{
    object pc = GetFirstPC();
    if (!GetIsObjectValid(pc))
    {
        DeleteLocalInt(GetModule(), "km_timer");
        return;
    }
    DelayCommand(0.5, ExecuteScript("km_tick", GetModule()));
    if (GetIsObjectValid(GetArea(pc))) AdvanceTransit(GetArea(pc));
    while (GetIsObjectValid(pc))
    {
        if (!GetIsDM(pc) && GetIsObjectValid(GetArea(pc))) TickRider(pc);
        pc = GetNextPC();
    }
}
