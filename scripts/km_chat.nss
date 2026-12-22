#include "km_game"

void main()
{
    object pc = GetPCChatSpeaker();
    string line = GetStringLowerCase(GetPCChatMessage());
    if (GetStringLeft(line, 1) != "!") return;
    if (!GetIsPC(pc) || GetIsDM(pc)) return;
    SetPCChatMessage("");
    Command(pc, GetStringRight(line, GetStringLength(line) - 1));
}
