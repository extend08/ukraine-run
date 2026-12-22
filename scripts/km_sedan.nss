// Four parking spaces shared by the area. The owner's object reference
// reserves a space while a player is driving, including across save/load.
const int KM_SEDANS = 4;

string SedanKey(int slot)
{
    return "km_vaz_" + IntToString(slot);
}

object SedanAt(object area, int slot)
{
    return GetLocalObject(area, SedanKey(slot));
}

location SedanHome(object area, int slot)
{
    // 18 real metres from a landmark on the district's 1:7 scale.
    vector p = Target(4);
    float bearing = 106.3;
    float offset = 286.3;
    if (slot == 2) { p = Target(1); offset = 196.3; }
    if (slot == 3) { p = Target(2); bearing = 16.3; offset = 16.3; }
    if (slot == 4) { p = Target(14); bearing = 16.3; }
    return Location(area, p + AngleToVector(offset) * 2.57, bearing);
}

void SpawnSedan(object area, int slot, location spot)
{
    object car = CreateObject(OBJECT_TYPE_CREATURE, "km_sedan", spot);
    if (!GetIsObjectValid(car)) return;
    SetPlotFlag(car, TRUE);
    SetLocalObject(area, SedanKey(slot), car);
}

void InitSedans(object area)
{
    int i = 1;
    while (i <= KM_SEDANS)
    {
        if (!GetIsObjectValid(SedanAt(area, i)) &&
            !GetIsObjectValid(GetLocalObject(area, SedanKey(i) + "_driver")))
            SpawnSedan(area, i, SedanHome(area, i));
        i++;
    }
}

int NearestSedan(object pc)
{
    int slot = 0;
    int i = 1;
    float best = 10000.0;
    while (i <= KM_SEDANS)
    {
        object car = SedanAt(GetArea(pc), i);
        if (GetIsObjectValid(car))
        {
            float d = GetDistanceBetween(pc, car);
            if (d >= 0.0 && d < best)
            {
                best = d;
                slot = i;
            }
        }
        i++;
    }
    return slot;
}

void ReturnSedan(object pc)
{
    int slot = GetLocalInt(pc, "km_sedan");
    if (slot == 0) return;
    object area = GetLocalObject(pc, "km_garage");
    DeleteLocalInt(pc, "km_sedan");
    DeleteLocalObject(pc, "km_garage");
    if (!GetIsObjectValid(area)) return;
    DeleteLocalObject(area, SedanKey(slot) + "_driver");
    if (area == GetArea(pc))
    {
        float a = GetFacing(pc);
        vector p = GetPosition(pc) + AngleToVector(a - 90.0) * 1.52;
        SpawnSedan(area, slot, Location(area, p, a));
    }
    if (!GetIsObjectValid(SedanAt(area, slot)))
        SpawnSedan(area, slot, SedanHome(area, slot));
}
