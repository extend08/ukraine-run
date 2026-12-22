#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <numbers>
#include <utility>
#include <vector>

namespace Dnipro
{
// All positions and sizes are metres in east/north order, including hulls.
struct Point { double X, Y; };

// Bearings in the city data are counterclockwise from east. Convert them to
// clockwise yaw from north.
inline constexpr double mapYaw(double degrees)
{
    return (90. - degrees) * std::numbers::pi / 180.;
}

class RoadRules
{
    // The playable rectangle in map metres, see world.json "bounds".
    double MinX = 0., MinY = 0., MaxX = 2240., MaxY = 2240.;
    static constexpr double CellWidth = 45.;
    int Side = 50;

    struct Polygon
    {
        std::vector<Point> points;
        double minX = 1.e9, minY = 1.e9, maxX = -1.e9, maxY = -1.e9;
        bool solid = true, camera = true;

        bool overlaps(double x, double y, double radius) const
        {
            if (x < minX-radius || x > maxX+radius || y < minY-radius || y > maxY+radius)
                return false;
            // A circle intersects a polygon when its centre is inside, or
            // when its nearest point on one of the edges is within radius.
            bool inside = false;
            Point a = points.back();
            for (const Point b : points)
            {
                const double dx = b.X-a.X, dy = b.Y-a.Y;
                const double u = x-a.X, v = y-a.Y;
                if ((a.Y > y) != (b.Y > y) && u < dx*v/dy) inside = !inside;
                const double len2 = dx*dx + dy*dy;
                const double t = len2 > 0 ? std::clamp((dx*u+dy*v)/len2, 0., 1.) : 0.;
                if ((u-dx*t)*(u-dx*t) + (v-dy*t)*(v-dy*t) < radius*radius) return true;
                a = b;
            }
            return inside;
        }
    };

    std::vector<Polygon> polygons;
    std::vector<std::vector<std::size_t>> cells;

    int cellX(double x) const
    {
        return (std::min)(Side-1, static_cast<int>((std::clamp(x, MinX, MaxX) - MinX) / CellWidth));
    }
    int cellY(double y) const
    {
        return (std::min)(Side-1, static_cast<int>((std::clamp(y, MinY, MaxY) - MinY) / CellWidth));
    }

public:
    RoadRules() : cells(static_cast<std::size_t>(Side) * Side) {}

    // Call before add(). Obstacles of the previous area are dropped.
    void area(double minX, double minY, double maxX, double maxY)
    {
        MinX = minX; MinY = minY; MaxX = maxX; MaxY = maxY;
        Side = (std::max)(1, static_cast<int>(std::ceil((std::max)(MaxX-MinX, MaxY-MinY) / CellWidth)));
        polygons.clear();
        cells.assign(static_cast<std::size_t>(Side) * Side, {});
    }

    void clear()
    {
        polygons.clear();
        for (auto& bucket : cells) bucket.clear();
    }

    // Buildings default to both layers. Water and low props are solid only.
    // Use (false,true) for roof overhangs that only stop the chase camera.
    void add(std::vector<Point> points, bool solid = true, bool camera = true)
    {
        if (points.size() < 3 || (!solid && !camera)) return;
        Polygon p;
        p.solid = solid;
        p.camera = camera;
        for (Point pt : points)
        {
            if (!std::isfinite(pt.X) || !std::isfinite(pt.Y)) return;
            p.minX = (std::min)(p.minX, pt.X);
            p.minY = (std::min)(p.minY, pt.Y);
            p.maxX = (std::max)(p.maxX, pt.X);
            p.maxY = (std::max)(p.maxY, pt.Y);
        }
        for (int i = cellX(p.minX); i <= cellX(p.maxX); ++i)
            for (int j = cellY(p.minY); j <= cellY(p.maxY); ++j)
                cells[j*Side + i].push_back(polygons.size());
        p.points = std::move(points);
        polygons.push_back(std::move(p));
    }

    bool blocked(double x, double y, double radius, bool cameraOnly = false) const
    {
        const double margin = 2. + radius;
        if (!(radius >= 0 && x >= MinX+margin && y >= MinY+margin && x <= MaxX-margin && y <= MaxY-margin))
            return true;
        for (int i = cellX(x-radius); i <= cellX(x+radius); ++i)
        {
            for (int j = cellY(y-radius); j <= cellY(y+radius); ++j)
            {
                for (const auto id : cells[j*Side + i])
                {
                    const Polygon& p = polygons[id];
                    if ((cameraOnly ? p.camera : p.solid) && p.overlaps(x, y, radius)) return true;
                }
            }
        }
        return false;
    }

    // Parked vehicles can move, so they are queried separately from the grid.
    static bool touches(double x, double y, double radius, double carX, double carY,
                        double carYaw, double width, double length)
    {
        const double dx = x-carX, dy = y-carY;
        if (std::abs(dx) > length+radius || std::abs(dy) > length+radius) return false;
        const double sn = std::sin(carYaw), cs = std::cos(carYaw);
        const double u = (std::max)(0., std::abs(cs*dx-sn*dy) - width*.5);
        const double v = (std::max)(0., std::abs(sn*dx+cs*dy) - length*.5);
        return u*u + v*v < radius*radius;
    }

    // Five overlapping circles cover the car nose, doors and rear bumper.
    // Supply a combined static + dynamic obstacle predicate excluding self.
    template<class Blocked>
    static bool hullClear(double x, double y, double yaw, double width, double length, Blocked&& occupied)
    {
        const double radius = width*.5;
        const double reach = (std::max)(0., length*.5 - radius*.81);
        const double sn = std::sin(yaw), cs = std::cos(yaw);
        for (int i = -2; i <= 2; ++i)
        {
            const double offset = i*reach*.5;
            if (occupied(x + sn*offset, y + cs*offset, radius)) return false;
        }
        return true;
    }
};
}
