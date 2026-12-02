#include <cambc.h>
#include <cstdio>

int main() {
    std::size_t index = 0;
    for (const auto& group : cambc::map::camp_groups()) {
        const auto handle = static_cast<cambc::handle_camp_group_t>(group);
        std::printf("GROUP %zu %u", index++, static_cast<unsigned>(handle));
        for (const auto& camp : group.camps()) {
            const auto pos = camp.spawn_position();
            std::printf(" %d,%d", pos.x, pos.y);
        }
        std::printf("\n");
    }
    std::fflush(stdout);
    cambc::end_turn();
}
