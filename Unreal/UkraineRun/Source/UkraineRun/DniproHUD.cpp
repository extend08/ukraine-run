#include "DniproHUD.h"

#include "DniproPawn.h"
#include "DniproState.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"

#include <algorithm>
#include <cmath>

namespace DniproCanvas
{
// Layout units scale with the shorter dimension. The live view keeps its
// corners pinned, even in a wide PIE viewport with the outliner open.
const FLinearColor Paper(.94f, .97f, 1.f);
const FLinearColor Fog(.54f, .65f, .76f);
const FLinearColor Amber(1.f, .49f, .035f);
const FLinearColor Cyan(.05f, .75f, .94f);
const FLinearColor Mint(.37f, .93f, .69f);
const FLinearColor Ink(.006f, .013f, .023f, .91f);
const FLinearColor Sheet(.009f, .02f, .033f);
const FLinearColor Raised(.026f, .053f, .081f);
const FLinearColor Chart(.016f, .037f, .053f);
const FLinearColor Road(.15f, .215f, .27f);
const FLinearColor Scrim(.001f, .005f, .011f, .76f);

struct FViewportMap
{
    double X, Y, Size, East, North, Scale, Sin, Cos;

    FViewportMap(double Left, double Top, double Width, double E, double N, double Span, double Angle)
        : X(Left), Y(Top), Size(Width), East(E), North(N), Scale(Width / Span),
          Sin(std::sin(Angle)), Cos(std::cos(Angle)) {}

    FVector2D Project(const FVector2D& P) const
    {
        const double U = P.X - East, V = P.Y - North;
        return FVector2D(X + .5*Size + (U*Cos - V*Sin)*Scale,
                         Y + .5*Size - (U*Sin + V*Cos)*Scale);
    }

    // Liang-Barsky clipping keeps long road segments out of adjacent HUD
    // controls, including segments with both endpoints outside the map.
    bool Clip(FVector2D& A, FVector2D& B) const
    {
        const FVector2D D = B-A;
        double T0 = 0, T1 = 1;
        const auto Edge = [&](double Step, double Margin)
        {
            if (Step == 0) return Margin >= 0;
            if (Step < 0) T0 = (std::max)(T0, Margin/Step);
            else T1 = (std::min)(T1, Margin/Step);
            return T0 <= T1;
        };
        if (!Edge(-D.X, A.X-X) || !Edge(D.X, X+Size-A.X) ||
            !Edge(-D.Y, A.Y-Y) || !Edge(D.Y, Y+Size-A.Y)) return false;
        B = A + D*T1;
        A += D*T0;
        return true;
    }
};

class FDriveDisplay
{
    AHUD& Hud;
    const FDniproState& S;
    UFont* Font;
    double K, W, H;

    float Px(double Value) const { return static_cast<float>(Value*K); }

    void Box(double X, double Y, double Width, double Height, FLinearColor Color) const
    {
        Hud.DrawRect(Color, Px(X), Px(Y), Px(Width), Px(Height));
    }

    void Stroke(double X, double Y, double X2, double Y2, FLinearColor Color, double Weight = 1.) const
    {
        Hud.DrawLine(Px(X), Px(Y), Px(X2), Px(Y2), Color, (std::max)(1.f, Px(Weight)));
    }

    // Align is 0 left, .5 centred or 1 right. Measure the real font so
    // long Ukrainian place names and custom engine fonts fit the same rows.
    void Label(const FString& Value, double X, double Y, double Height, FLinearColor Color,
               double Align = 0, double Limit = 0) const
    {
        if (Value.IsEmpty()) return;
        float Width = 0, NativeHeight = 0;
        Hud.GetTextSize(Value, Width, NativeHeight, Font, 1.f);
        if (Width <= 0 || NativeHeight <= 0) return;
        float Scale = Px(Height) / NativeHeight;
        if (Limit > 0) Scale = (std::min)(Scale, Px(Limit) / Width);
        Hud.DrawText(Value, Color, Px(X) - static_cast<float>(Align)*Width*Scale,
                     Px(Y) + .5f*(Px(Height)-NativeHeight*Scale), Font, Scale, false);
    }

    static FString Distance(double Metres)
    {
        if (Metres < 1000.) return FString::Printf(TEXT("%d м"), static_cast<int32>(std::lround(Metres)));
        return FString::Printf(TEXT("%.1f км"), Metres / 1000.).Replace(TEXT("."), TEXT(","));
    }

    void Arrow(double X, double Y, double Angle, double Size, FLinearColor Color) const
    {
        const double Sn = std::sin(Angle), Cs = std::cos(Angle);
        const double TipX = X + Sn*Size, TipY = Y - Cs*Size;
        for (double Side : {-1., 1.})
        {
            const double EndX = X + (Side*Cs*.68 - Sn*.74)*Size;
            const double EndY = Y + (Side*Sn*.68 + Cs*.74)*Size;
            Stroke(TipX, TipY, EndX, EndY, Color, 3.4);
            Stroke(EndX, EndY, X - Sn*.28*Size, Y + Cs*.28*Size, Color, 2.);
        }
    }

    void Roads(const FViewportMap& Map, bool Overview) const
    {
        Box(Map.X, Map.Y, Map.Size, Map.Size, Chart);
        if (Overview)
        {
            for (int32 I = 1; I < 8; ++I)
            {
                const double T = Map.Size*I/8;
                Stroke(Map.X, Map.Y+T, Map.X+Map.Size, Map.Y+T, Raised);
                Stroke(Map.X+T, Map.Y, Map.X+T, Map.Y+Map.Size, Raised);
            }
        }
        const auto Segment = [&](FVector2D A, FVector2D B, FLinearColor Color, double Weight)
        {
            if (Map.Clip(A, B)) Stroke(A.X, A.Y, B.X, B.Y, Color, Weight);
        };
        for (const auto& Line : S.Roads)
        {
            if (Line.Num() < 2) continue;
            FVector2D A = Map.Project(Line[0]);
            for (int32 I = 1; I < Line.Num(); ++I)
            {
                const FVector2D B = Map.Project(Line[I]);
                Segment(A, B, Road, Overview ? 1.45 : 3.3);
                A = B;
            }
        }
        if (S.HasTarget)
        {
            FVector2D A = Map.Project(FVector2D(S.Sim.x, S.Sim.y));
            for (const FVector2D& Point : S.Route)
            {
                const FVector2D B = Map.Project(Point);
                Segment(A, B, Amber, Overview ? 3. : 4.4);
                A = B;
            }
            // Without a computed route, show the goal at the map edge.
            FVector2D Delta = Map.Project(S.Target) - FVector2D(Map.X+Map.Size*.5, Map.Y+Map.Size*.5);
            const double Extent = (std::max)(std::abs(Delta.X), std::abs(Delta.Y));
            if (Extent > Map.Size*.5-9.) Delta *= (Map.Size*.5-9.)/Extent;
            const double X = Map.X+Map.Size*.5+Delta.X, Y = Map.Y+Map.Size*.5+Delta.Y;
            Box(X-6, Y-6, 12, 12, Ink);
            Box(X-4, Y-4, 8, 8, Amber);
        }
    }

    void Details(const FViewportMap& Map, int32 Selected) const
    {
        const FVector2D Me = Map.Project(FVector2D(S.Sim.x, S.Sim.y));
        const FVector2D Focus = Map.Project(S.Pins[Selected].At);
        for (const auto& Area : S.Town.Areas)
        {
            const FVector2D At = Map.Project(Area.Label);
            Label(Area.Name, FMath::Clamp(At.X, Map.X+80., Map.X+Map.Size-80.), FMath::Clamp(At.Y, Map.Y+25., Map.Y+Map.Size-80.), 21, Fog, .5);
        }
        // Only label separated landmarks. The selected pin always wins,
        // even among close viewpoints in the same courtyard.
        TArray<FVector2D> Claimed;
        Claimed.Add(Me);
        Claimed.Add(Focus);
        const double OffY = Focus.Y < Map.Y+49. ? 32 : -32;
        Claimed.Add(Focus + FVector2D(0., OffY));
        for (int32 Id : S.Town.Labels)
        {
            const FVector2D Pos = Map.Project(S.Pins[Id].At);
            bool Free = true;
            for (const FVector2D& Other : Claimed)
                if ((Pos-Other).SizeSquared() < 39.*39.) { Free = false; break; }
            if (!Free) continue;
            Claimed.Add(Pos);
            Box(Pos.X-14, Pos.Y-11, 28, 22, Sheet);
            Label(FString::Printf(TEXT("%02d"), Id+1), Pos.X, Pos.Y-8, 16, Paper, .5);
        }
        Arrow(Me.X, Me.Y, S.Sim.yaw, 12, Cyan);
        Stroke(Focus.X, Focus.Y, Focus.X, Focus.Y+OffY, Amber, 2.);
        Box(Focus.X-4, Focus.Y-4, 8, 8, Amber);
        Box(Focus.X-19, Focus.Y+OffY-13, 38, 26, Amber);
        Label(FString::Printf(TEXT("%02d"), Selected+1), Focus.X, Focus.Y+OffY-10, 20, Sheet, .5);
        const double Bar = Map.Scale*250;
        Box(Map.X+14, Map.Y+Map.Size-47, Bar+24, 33, Ink);
        Label(TEXT("250 м"), Map.X+26, Map.Y+Map.Size-43, 15, Paper);
        Box(Map.X+26, Map.Y+Map.Size-23, Bar, 2, Paper);
        Label(TEXT("Пн"), Map.X+Map.Size-29, Map.Y+21, 16, Paper, .5);
        Arrow(Map.X+Map.Size-29, Map.Y+52, 0, 9, Paper);
    }

    // The list of installed cities, in place of the places on the map screen.
    void Cities(double X, double Y) const
    {
        const int32 Count = S.Towns.Num(), Visible = FMath::Min(11, Count);
        const int32 Start = FMath::Clamp(S.TownPick-Visible/2, 0, Count-Visible);
        Label(FString::Printf(TEXT("%02d / %02d"), S.TownPick+1, Count), X+410, Y+65, 19, Fog, 1);
        for (int32 Row = 0; Row < Visible; ++Row)
        {
            const int32 Index = Start+Row;
            const double Top = Y+112+39*Row;
            const bool Active = Index == S.TownPick;
            if (Active) Box(X+18, Top, 390, 37, Amber);
            Label(S.Towns[Index].Title, X+31, Top+7, 21, Active ? Sheet : Paper, 0, 362);
        }
        Label(TEXT("Enter    Поїхати в місто"), X+26, Y+590, 20, Amber);
        Label(TEXT("C    Назад до карти"), X+26, Y+619, 20, Paper);
        Label(TEXT("Кожне місто — тека в cities/ від людей, які там живуть."), X+470, Y+112, 21, Paper, 0, 640);
        Label(TEXT("Своє додає команда Add-City.cmd, покроково: cities/README.md"), X+470, Y+148, 18, Fog, 0, 640);
    }

    void Overview() const
    {
        const double X = (W-1144)*.5, Y = (H-704)*.5;
        Box(0, 0, W, H, Scrim);
        Box(X, Y, 1144, 704, Sheet);
        Box(X, Y, 440, 3, Amber);
        Label(TEXT("UKRAINE RUN    /    НАВІГАЦІЯ"), X+26, Y+23, 16, Amber);
        Label(S.TownsOpen ? TEXT("Міста") : TEXT("Карта району"), X+25, Y+53, 38, Paper);
        if (S.TownsOpen) { Cities(X, Y); return; }
        const int32 Count = S.Pins.Num();
        if (!Count) return;
        const int32 Selected = FMath::Clamp(S.Selected, 0, Count-1);
        const int32 Visible = FMath::Min(11, Count);
        const int32 Start = FMath::Clamp(Selected-Visible/2, 0, Count-Visible);
        Label(FString::Printf(TEXT("%02d / %02d"), Selected+1, Count), X+410, Y+65, 19, Fog, 1);
        for (int32 Row = 0; Row < Visible; ++Row)
        {
            const int32 Index = Start+Row;
            const double Top = Y+112+39*Row;
            const bool Active = Index == Selected;
            if (Active) Box(X+18, Top, 390, 37, Amber);
            Label(FString::Printf(TEXT("%02d"), Index+1), X+31, Top+9, 18, Active ? Sheet : Fog);
            Label(S.Pins[Index].Name, X+73, Top+7, 21, Active ? Sheet : Paper, 0, 320);
        }
        Box(X+419, Y+112, 3, 427, Raised);
        Box(X+419, Y+112+427.*Start/Count, 3, 427.*Visible/Count, Fog);
        Label(TEXT("Вгору / вниз    •    PgUp / PgDn"), X+26, Y+555, 17, Fog);
        if (S.JobIndex >= 0)
            Label(TEXT("Триває доставка"), X+26, Y+595, 20, Amber);
        else
        {
            Label(TEXT("Enter    Перенестися"), X+26, Y+590, 20, Amber);
            Label(TEXT("Пробіл    Обрати ціль"), X+26, Y+619, 20, Paper);
        }
        Label(TEXT("M    Закрити карту"), X+26, Y+658, 18, Fog);
        if (S.Towns.Num() > 1) Label(TEXT("C    Інше місто"), X+408, Y+658, 18, Mint, 1);
        // The whole map with a margin.
        const auto& T = S.Town;
        const FViewportMap Map(X+440, Y, 704, (T.MinX+T.MaxX)*.5, (T.MinY+T.MaxY)*.5,
                               FMath::Max(T.MaxX-T.MinX, T.MaxY-T.MinY)*1.075, 0);
        Roads(Map, true);
        Details(Map, Selected);
    }

    void Settings() const
    {
        const double X = (W-632)*.5, Y = (H-470)*.5;
        Box(0, 0, W, H, Scrim);
        Box(X, Y, 632, 470, Sheet);
        Box(X, Y, 632, 3, Amber);
        Label(TEXT("ПАУЗА"), X+34, Y+26, 17, Amber);
        Label(TEXT("Керування й камера"), X+33, Y+55, 36, Paper);
        const TCHAR* Names[] = {TEXT("Швидкість керма"), TEXT("Чутливість миші"),
                                TEXT("Швидкість камери в поворотах"), TEXT("Повертати камеру за спину")};
        const double Values[] = {S.Sim.steering, S.Sim.sensitivity, S.Sim.follow};
        for (int32 I = 0; I < 4; ++I)
        {
            const double Row = Y+112+I*62;
            const bool Active = S.Preference == I;
            if (Active)
            {
                Box(X+22, Row, 588, 59, Raised);
                Box(X+22, Row, 3, 59, Amber);
            }
            Label(Names[I], X+39, Row+16, 21, Active ? Paper : Fog, 0, 323);
            if (I < 3)
            {
                const double Ratio = std::clamp((Values[I]-.5)/1.1, 0., 1.);
                Box(X+380, Row+27, 138, 4, Road);
                Box(X+380, Row+27, Ratio*138, 4, Active ? Amber : Fog);
                Box(X+377+Ratio*138, Row+23, 6, 12, Paper);
                Label(FString::Printf(TEXT("%d%%"), static_cast<int32>(std::lround(Values[I]*100))),
                      X+593, Row+17, 20, Active ? Amber : Paper, 1, 64);
            }
            else Label(S.Sim.autoCenter ? TEXT("Увімкнено") : TEXT("Вимкнено"),
                       X+593, Row+17, 20, Active ? Amber : Paper, 1);
        }
        Label(TEXT("Вгору / вниз    Вибрати          Ліворуч / праворуч    Змінити"),
              X+36, Y+379, 18, Fog, 0, 553);
        Label(TEXT("P    Продовжити"), X+36, Y+420, 20, Amber);
    }

    void RadioPanel() const
    {
        const double X=(W-800)*.5,Y=(H-566)*.5;
        Box(0,0,W,H,Scrim);
        Box(X,Y,800,566,Sheet);
        Box(X,Y,800,3,Amber);
        Label(S.Town.Name.ToUpper()+TEXT("  /  ВУЛИЧНЕ РАДІО"),X+28,Y+22,19,Amber);
        Label(S.RadioPlaying?S.TrackName:TEXT("Ефір вимкнено"),X+28,Y+57,30,Paper,0,632);
        Label(FString::Printf(TEXT("%d%%"),S.RadioLevel),X+770,Y+54,32,Mint,1);
        const TCHAR* Tracks[]={TEXT("Scott Altham ft FORENSIC - Be Cool"),TEXT("Kwame ft FORENSIC - We Do It Live (Djiz Rmx)"),
            TEXT("Alexandr Zhelanov - Gang$tazz"),TEXT("Terror Zone ft Ms.Vybe - M.U.S.T.A.N.G Remix")};
        const TCHAR* Sources[]={TEXT("ccmixter.org/files/scottaltham/12563   •   FORENSIC & Sol   /   4nsic/12177"),
            TEXT("ccmixter.org/files/djiz/9435   •   FORENSIC, SOL & HENNESSEY   /   4nsic/8966"),
            TEXT("opengameart.org/content/gangtazz   •   Alexandr Zhelanov"),
            TEXT("ccmixter.org/files/Mrno/10678   •   Ms.Vybe   /   kendra/3301")};
        const TCHAR* Codes[]={TEXT("3.0"),TEXT("2.5"),TEXT("4.0"),TEXT("2.5")};
        for (int I=0;I<4;++I)
        {
            const double Top=Y+111+I*73;
            const bool Live=S.RadioPlaying && S.TrackName==Tracks[I];
            Box(X+22,Top,756,67,Live?Raised:Chart);
            if (Live) Box(X+22,Top,3,67,Amber);
            Label(FString::Printf(TEXT("0%d"),I+1),X+38,Top+12,18,Live?Amber:Fog);
            Label(Tracks[I],X+78,Top+9,21,Live?Amber:Paper,0,525);
            Label(FString(TEXT("CC BY "))+Codes[I],X+760,Top+11,17,Fog,1);
            Label(Sources[I],X+78,Top+37,15,Fog,0,678);
        }
        Label(TEXT("creativecommons.org/licenses/by/    •    Записи конвертовано у WAV і вирівняно за гучністю"),
             X+28,Y+415,15,Fog,0,744);
        Label(TEXT("L    Увімкнути / вимкнути       N    Далі       [  ]    Гучність       I    Закрити"),X+28,Y+461,20,Paper,0,744);
        Label(S.AmbientOn?TEXT("O    Звуки міста увімкнено"):TEXT("O    Звуки міста вимкнено"),X+28,Y+506,19,Mint);
        Label(TEXT("Треки можуть містити лайку"),X+770,Y+508,17,Fog,1);
    }

    void Drive() const
    {
        const auto& Sim = S.Sim;
        const bool Tour = S.TourIndex >= 0, Job = S.JobIndex >= 0;
        const double X = W-386;
        Box(32, 32, 252, 76, Ink);
        for (int32 I = 0; I < 2; ++I) Stroke(49+11*I, 71, 62+11*I, 44, Amber, 6.);
        Label(TEXT("UKRAINE"), 86, 39, 34, Paper, 0, 118);
        Label(TEXT("RUN"), 210, 39, 34, Amber, 0, 61);
        const auto* Area = S.Town.Areas.FindByPredicate([&](const FDniproArea& A)
        {
            return Sim.x > A.Box.Min.X && Sim.y > A.Box.Min.Y && Sim.x < A.Box.Max.X && Sim.y < A.Box.Max.Y;
        });
        Label(S.Studio ? FString(TEXT("ЗНІМАЛЬНИЙ МАЙДАНЧИК")) : Area ? S.Town.Caption+TEXT("    /    ")+Area->Name.ToUpper() : S.Town.Caption,
              49, 78, 15, Fog, 0, 205);
        if (S.RadioPlaying)
        {
            Box(32,115,315,57,Ink);
            Box(32,115,3,57,Amber);
            Label(S.Town.Radio,47,121,16,Amber,0,96);
            Label(TEXT("L    Вимк.     N    Далі     I    Радіо"),332,121,14,Fog,1,194);
            Label(S.TrackName,47,144,18,Paper,0,283);
        }
        else
        {
            Box(32,115,252,32,Ink);
            Label(TEXT("L    ")+S.Town.Radio+TEXT("       I    Радіо"),47,122,16,Fog,0,225);
        }
        Box(X, 32, 354, 127, Ink);
        Box(X, 32, 354, 3, Amber);
        const FString Status = S.Studio ? FString::Printf(TEXT("ДЕКОРАЦІЇ    %02d / 08"),S.Collapsed) : Tour ? FString::Printf(TEXT("КОЛО    %02d / %02d"), S.TourIndex+1, S.Town.Tour.Num()) :
            Job ? FString::Printf(TEXT("ДОСТАВКА    %d / %d"), S.JobIndex+1, S.Town.Stops.Num()) :
            FString(Sim.ride ? TEXT("ВІЛЬНА ЇЗДА") : TEXT("ПІШКИ"));
        Label(Status, X+18, 50, 17, Amber, 0, 210);
        Label(FString::Printf(TEXT("%d ₴"), S.Cash), X+334, 50, 17, Mint, 1, 100);
        Label(S.Studio ? FString(TEXT("K    Обвал декорації")) : S.HasTarget ? S.TargetName : FString(TEXT("Куди далі?")), X+18, 79, 25, Paper, 0, 316);
        if (S.Studio) Label(TEXT("R    Відновити       B    До міста"),X+18,120,18,Fog);
        else if (S.HasTarget)
        {
            const FVector2D Here(Sim.x, Sim.y);
            FVector2D Aim = S.Target;
            double Remaining = (S.Target-Here).Size();
            if (S.Route.Num() > 1 && (S.Route.Last()-S.Target).SizeSquared() < 1.)
            {
                // The GPS starts its polyline at the last sampled position.
                // Skip that point to avoid telling a moving rider to turn back.
                FVector2D Last = Here;
                Remaining = 0;
                bool FoundAim = false;
                for (int32 I = 1; I < S.Route.Num(); ++I)
                {
                    const auto& P = S.Route[I];
                    Remaining += (P-Last).Size();
                    Last = P;
                    if (!FoundAim && (P-Here).SizeSquared() > 81.)
                    {
                        Aim = P;
                        FoundAim = true;
                    }
                }
            }
            const double Dir = std::atan2(Aim.X-Here.X, Aim.Y-Here.Y) - Sim.eye;
            Arrow(X+30, 130, Dir, 10, Amber);
            Label(Distance(Remaining) + TEXT(" до цілі"), X+53, 120, 19, Fog, 0, 186);
        }
        else Label(TEXT("M    Вибрати місце на карті"), X+18, 120, 18, Fog);
        if (Job) Label(FString::Printf(TEXT("%d с"), static_cast<int32>(std::ceil(S.Seconds))), X+334, 120, 19, Amber, 1);

        if (!S.Notice.IsEmpty())
        {
            Box(W*.5-236, 42, 472, 46, Ink);
            Box(W*.5-236, 42, 3, 46, Amber);
            Label(S.Notice, W*.5, 54, 21, Paper, .5, 438);
        }
        const FViewportMap Mini(35, H-230, 190, Sim.x, Sim.y, S.Studio?118.:222.+std::abs(Sim.speed)*4., Sim.eye);
        Box(32, H-233, 196, 196, Ink);
        if (S.Studio)
        {
            Box(Mini.X,Mini.Y,Mini.Size,Mini.Size,Chart);
            const auto Path=[&](double X0,double Y0,double X1,double Y1)
            {
                auto A=Mini.Project(FVector2D(X0,Y0)),B=Mini.Project(FVector2D(X1,Y1));
                if (Mini.Clip(A,B)) Stroke(A.X,A.Y,B.X,B.Y,Road,6.);
            };
            for (double D:{-23.4,0.,23.4}) Path(816.,1696.+D,888.,1696.+D);
            for (double D:{-36.,0.,36.}) Path(852.+D,1672.6,852.+D,1719.4);
        }
        else Roads(Mini, false);
        Arrow(130, H-135, Sim.yaw-Sim.eye, 11, Cyan);
        Label(TEXT("Пн"), 130-78*Mini.Sin, H-143-78*Mini.Cos, 16, Paper, .5);
        Box(W-253, H-170, 221, 133, Ink);
        if (Sim.ride && Sim.damage>.004)
        {
            const auto Warning=Sim.damage>.56?FLinearColor(.99f,.15f,.06f):Amber;
            Box(W-253,H-215,221,39,Ink);
            Label(TEXT("Стан"),W-235,H-204,16,Fog);
            Box(W-183,H-199,76,7,Road);
            Box(W-183,H-199,76*(1.-Sim.damage),7,Warning);
            Label(FString::Printf(TEXT("%d%%"),FMath::RoundToInt(100.*(1.-Sim.damage))),W-49,H-205,17,Warning,1,55);
        }
        if (!Sim.ride && !S.Studio)
        {
            // On foot: health, and the fists or the Makarov with its rounds.
            const auto Tone=S.Health<35.f?FLinearColor(.99f,.15f,.06f):Amber;
            Box(W-253,H-215,221,39,Ink);
            Label(S.Weapon?(S.Reloading>0.f?FString(TEXT("ПМ  перезарядка")):FString::Printf(TEXT("ПМ  %d/8"),S.Rounds))
                          :FString(TEXT("Кулаки")),W-235,H-204,16,Fog,0,96);
            Box(W-133,H-199,76,7,Road);
            Box(W-133,H-199,76*FMath::Clamp(S.Health/100.f,0.f,1.f),7,Tone);
            Label(FString::Printf(TEXT("%d"),FMath::RoundToInt(S.Health)),W-49,H-205,17,Tone,1,40);
        }
        if (!S.Studio)
        {
            Box(W-253,H-29,221,21,Ink);
            Label(Sim.ride?TEXT("ЛКМ  Постріл    K  Пробоїна"):S.Weapon?TEXT("ЛКМ Вогонь  ПКМ Приціл  Q"):
                  TEXT("ЛКМ  Удар     Q  Зброя"),W-142,H-26,14,Paper,.5,210);
            const auto Tint=S.Feedback>0?Amber:Paper;
            Box(W*.5-2.5,H*.5-2.5,5,5,FLinearColor(0,0,0,.56f));
            Box(W*.5-1.5,H*.5-1.5,3,3,Tint);
            if (S.Feedback>0) for (int A:{-1,1}) for (int B:{-1,1})
                Stroke(W*.5+A*5,H*.5+B*5,W*.5+A*10,H*.5+B*10,Tint,1.6);
        }
        Label(Sim.ride ? S.VehicleName : FString(TEXT("Пішки")), W-49, H-155, 19, Paper, 1, 189);
        Label(FString::FromInt(static_cast<int32>(std::lround(std::abs(Sim.speed)*3.6))), W-106, H-132, 66, Paper, 1, 115);
        Label(TEXT("км/год"), W-48, H-98, 17, Fog, 1);
        if (Sim.ride && Sim.speed < -.1) Label(TEXT("R"), W-220, H-112, 23, Amber);
        const double Limit = Sim.car ? Sim.carTop : Sim.ride ? 17.4 : 5.7;
        for (int32 I = 0; I < 19; ++I)
            Box(W-236+I*10, H-60, 8, 6, I < std::abs(Sim.speed)*19/Limit ? Amber : Road);

        Box(W*.5-367, H-113, 734, 76, Ink);
        const auto Key = [&](int32 Row, double Offset, const TCHAR* Cap, const TCHAR* Action,
                             double Span, double CapWidth = 23.)
        {
            const double Left = W*.5-350.+Offset, Top = H-104.+Row*32.;
            Box(Left, Top, CapWidth, 24., Raised);
            Label(Cap, Left+CapWidth*.5, Top+3., 17., Row == 0 ? Amber : Paper, .5, CapWidth-5.);
            Label(Action, Left+CapWidth+6., Top+3., 17., Row == 0 ? Paper : Fog, 0., Span-CapWidth-13.);
        };
        Key(0, 0, TEXT("WASD"), TEXT("Рух"), 107, 54);
        Key(0, 107, TEXT("Пробіл"), TEXT("Гальмо"), 142, 66);
        Key(0, 249, TEXT("F"), Sim.ride ? TEXT("Вийти") : TEXT("Сісти"), 104);
        Key(0, 353, S.Studio?TEXT("K"):TEXT("E"), S.Studio?TEXT("Обвал"):TEXT("До авто"), 113);
        Key(0, 466, S.Studio?TEXT("R"):TEXT("M"), S.Studio?TEXT("Заново"):TEXT("Карта"), 100);
        Key(0, 566, TEXT("P"), TEXT("Керування"), 141);
        if (!S.Studio)
        {
            if (!S.Town.Tour.IsEmpty()) Key(1, 0, TEXT("G"), TEXT("Коло"), 84);
            Key(1, 84, TEXT("J"), TEXT("Доставка"), 115);
        }
        else Key(1, 0, TEXT("X"), TEXT("За спину"), 185);
        Key(1, 199, TEXT("1–7"), TEXT("Місця"), 107, 36);
        Key(1, 306, TEXT("C"), TEXT("Камера"), 99);
        Key(1, 405, TEXT("T"), TEXT("Сонце"), 89);
        if (S.Town.FilmSet) Key(1, 494, TEXT("B"), S.Studio?TEXT("У місто"):TEXT("Зйомки"), 106);
        Key(1, 600, TEXT("H"), TEXT("Сховати"), 107);
    }

public:
    FDriveDisplay(AHUD& Owner, const FDniproState& State, double Width, double Height)
        : Hud(Owner), S(State), Font(UEngine::GetLargeFont()), K((std::min)(Width/1320., Height/800.)),
          W(Width/K), H(Height/K) {}

    void Paint() const
    {
        if (S.Settings) Settings();
        else if (S.MapOpen) Overview();
        else if (S.RadioInfo) RadioPanel();
        else if (!S.Hidden) Drive();
        Box(32, H-29, 216, 21, Ink);
        Label(TEXT("© OpenStreetMap contributors"), 39, H-26, 14, Paper, 0, 202);
    }
};
}

void ADniproHUD::DrawHUD()
{
    Super::DrawHUD();
    if (!Canvas || Canvas->SizeX <= 0 || Canvas->SizeY <= 0) return;
    const ADniproPawn* Pilot = Cast<ADniproPawn>(GetOwningPawn());
    if (!Pilot) return;
    DniproCanvas::FDriveDisplay(*this, Pilot->State, Canvas->SizeX, Canvas->SizeY).Paint();
}
