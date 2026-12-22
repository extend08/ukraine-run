// Module OnClientEnter. The area may not be available until a later frame.
void main()
{
    object pc = GetEnteringObject();
    if (!GetIsPC(pc) || GetIsDM(pc)) return;
    SetLocalInt(pc, "km_init", TRUE);
    object mod = GetModule();
    if (GetLocalInt(mod, "km_timer")) return;
    SetLocalInt(mod, "km_timer", TRUE);
    DelayCommand(0.5, ExecuteScript("km_tick", mod));
}
