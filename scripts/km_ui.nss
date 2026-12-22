#include "km_game"

// Bound by NuiCreate, so no module-wide OnNuiEvent handler is needed.
void main()
{
    object pc = NuiGetEventPlayer();
    if (NuiGetEventType() != "click" || !GetIsPC(pc)) return;
    if (NuiGetWindowId(pc, NuiGetEventWindow()) != "ukrainerun") return;
    Command(pc, NuiGetEventElement());
}
