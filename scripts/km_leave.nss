#include "km_game"

void main()
{
    object pc = GetExitingObject();
    if (!GetIsObjectValid(pc) || !GetLocalInt(pc, "km_ready")) return;
    EndRoute(pc);
    RestoreRider(pc);
    RemoveParked(pc);
    DeleteLocalInt(pc, "km_ready");
}
