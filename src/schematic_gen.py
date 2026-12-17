import mcschematic
from constants import *

STRUCT_DROPPERS_SINGLE_EVEN = mcschematic.MCStructure()
STRUCT_DROPPERS_DOUBLE_EVEN = mcschematic.MCStructure()
STRUCT_DROPPERHOPPER_EVEN = mcschematic.MCStructure()
STRUCT_DROPPERS_SINGLE_ODD = mcschematic.MCStructure()
STRUCT_DROPPERS_DOUBLE_ODD = mcschematic.MCStructure()
STRUCT_DROPPERHOPPER_ODD = mcschematic.MCStructure()


class StringLengthError(Exception):
    pass


# minecraft:dropper[facing=east,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}
# minecraft:hopper[enabled=false,facing=east]{Items:[],TransferCooldown:0}
def initialize_structures():
    # STRUCT_DROPPERS_SINGLE_EVEN
    STRUCT_DROPPERS_SINGLE_EVEN.setBlock(
        (0, 0, 0),
        "minecraft:dropper[facing=east,triggered=false]{Items:[]}",
    )
    STRUCT_DROPPERS_SINGLE_EVEN.setBlock(
        (1, 0, 0),
        'minecraft:dropper[facing=west,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )

    # STRUCT_DROPPERS_DOUBLE_EVEN
    STRUCT_DROPPERS_DOUBLE_EVEN.setBlock(
        (0, 0, 0),
        'minecraft:dropper[facing=east,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )
    STRUCT_DROPPERS_DOUBLE_EVEN.setBlock(
        (1, 0, 0),
        'minecraft:dropper[facing=west,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )

    # STRUCT_DROPPERHOPPER_EVEN
    STRUCT_DROPPERHOPPER_EVEN.setBlock(
        (0, 0, 0),
        "minecraft:hopper[enabled=false,facing=east]{Items:[],TransferCooldown:0}",
    )
    STRUCT_DROPPERHOPPER_EVEN.setBlock(
        (1, 0, 0), "minecraft:dispenser[facing=down,triggered=false]{Items:[]}"
    )

    # STRUCT_DROPPERS_SINGLE_ODD
    STRUCT_DROPPERS_SINGLE_ODD.setBlock(
        (0, 0, 0),
        'minecraft:dropper[facing=east,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )
    STRUCT_DROPPERS_SINGLE_ODD.setBlock(
        (1, 0, 0), "minecraft:dropper[facing=west,triggered=false]{Items:[]}"
    )

    # STRUCT_DROPPERS_DOUBLE_ODD
    STRUCT_DROPPERS_DOUBLE_ODD.setBlock(
        (0, 0, 0),
        'minecraft:dropper[facing=east,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )
    STRUCT_DROPPERS_DOUBLE_ODD.setBlock(
        (1, 0, 0),
        'minecraft:dropper[facing=west,triggered=false]{Items:[{Slot:0b,count:1,id:"minecraft:redstone_torch"}]}',
    )

    # STRUCT_DROPPERHOPPER_ODD
    STRUCT_DROPPERHOPPER_ODD.setBlock(
        (0, 0, 0),
        "minecraft:dispenser[facing=down,triggered=false]{Items:[]}",
    )
    STRUCT_DROPPERHOPPER_ODD.setBlock(
        (1, 0, 0),
        "minecraft:hopper[enabled=false,facing=west]{Items:[],TransferCooldown:0}",
    )


def split_grid(grid: list[list[int]]):
    grid_even = []
    grid_odd = []

    for index, row in enumerate(grid):
        if index % 2 == 0:
            grid_even.append(row)
        else:
            grid_odd.append(row)

    # append empty rows as needed to be a multiple of 4
    grid_even.extend([[0] * 5] * ((4 - (len(grid_even) % 4)) % 4))
    grid_odd.extend([[0] * 5] * ((4 - (len(grid_odd) % 4)) % 4))

    return grid_even, grid_odd


def extract_patterns(grid: list[list[int]]) -> tuple[list[int], ...]:
    columns = [[] for _ in range(5)]

    for i in range(0, len(grid), 4):
        chunk = grid[i : i + 4]
        patterns = [0b0000] * 5

        for row in chunk:
            for c in range(5):
                patterns[c] = (patterns[c] << 1) | row[c]

        # pad remaining bits
        missing_rows = 4 - len(chunk)
        if missing_rows > 0:
            patterns = [p << missing_rows for p in patterns]

        for c in range(5):
            columns[c].append(patterns[c])

    # remove trailing 0b0000 patterns
    for column in columns:
        while column and column[-1] == 0b0000:
            column.pop()

    return tuple(columns)


def new_disc(slot: int, pattern: int):
    disc_name = SIGNAL_STRENGTH_TO_DISC_NAME[GREY_CODE[pattern]]
    return '{item:{count:1,id:"' + disc_name + '"},slot:' + str(slot) + "}"


# {item:{count:64,id:"minecraft:white_wool"},slot:0}
def new_wool(slot: int, color_index: int, count: int):
    wool_name = WOOL_BLOCK_IDS[color_index]
    return (
        "{item:{count:"
        + str(count)
        + ',id:"'
        + wool_name
        + '"},slot:'
        + str(slot)
        + "}"
    )


# minecraft:chest[facing=south,type=right,waterlogged=false]{Items:[{Slot:0b,count:1,id:"minecraft:shulker_box",components:{"minecraft:container":[{slot:0,item:{count:1,id:"minecraft:music_disc_blocks"}}],"minecraft:custom_name":{"text":"1"}}}]}
def create_shulker(current_shulker: int, contents: str):
    # print("creating shulker with contents: " + contents)
    slot = (current_shulker - 1) % 27
    # remove trailing comma
    if len(contents) > 0:
        contents = contents[: len(contents) - 1]
    return (
        "{Slot:"
        + str(slot)
        + 'b,count:1,id:"minecraft:shulker_box",components:{"minecraft:container":['
        + contents
        + "]}}"
    )


# minecraft:chest[facing=south,type=right,waterlogged=false]{Items:[{Slot:0b,count:1,id:"minecraft:shulker_box",components:{"minecraft:container":[{slot:0,item:{count:1,id:"minecraft:music_disc_blocks"}}],"minecraft:custom_name":{"text":"1"}}}]}
def create_chest(type: str, contents: str):
    # remove trailing comma
    if len(contents) > 0:
        contents = contents[: len(contents) - 1]
    return (
        "minecraft:chest[facing=south,type="
        + type
        + ",waterlogged=false]{Items:["
        + contents
        + "]}"
    )


def build_chests_from_patterns(patterns: list):
    chest_r = ""
    chest_l = ""
    shulker_str = ""
    zero_count = 0
    wool_index = 0
    current_slot = 0
    current_shulker = 1
    item_count = 0

    for index, pattern in enumerate(patterns):
        # rectify the running slot number to 0-26
        fixed_slot = current_slot % 27
        # print("index: " + str(index))
        # print("pattern: " + str(pattern))

        # read the current pattern and insert items
        if pattern == 0b0000:
            zero_count += 1
            if (
                index == len(patterns) - 1
                or patterns[index + 1] != 0b0000
                or zero_count == 64
            ):
                shulker_str += new_wool(fixed_slot, wool_index, zero_count) + ","
                item_count += zero_count
                wool_index = (wool_index + 1) % 16 if zero_count < 64 else wool_index
                zero_count = 0
                current_slot += 1
                fixed_slot += 1
        else:
            shulker_str += new_disc(fixed_slot, pattern) + ","
            item_count += 1
            current_slot += 1
            fixed_slot += 1

        # if the new fixed slot goes beyond 26, create a shulker and put it in the appropriate chest
        if index == len(patterns) - 1 or fixed_slot >= 27:
            if item_count < MIN_SHULKER_FILL:
                shulker_str += (
                    new_wool(fixed_slot, wool_index, MIN_SHULKER_FILL - item_count)
                    + ","
                )

            shulker_str = create_shulker(current_shulker, shulker_str)

            if current_shulker <= 27:
                chest_r += shulker_str + ","
            else:
                chest_l += shulker_str + ","

            # reset the shulker string and increment current shulker
            shulker_str = ""
            wool_index = 0
            item_count = 0
            current_shulker += 1

            # throw error if we have filled the final shulker and there are more patterns
            if current_shulker > 54 and index < len(patterns) - 1:
                raise StringLengthError("String too long")

    # create the right and left chests
    chest_r = create_chest("right", chest_r)
    chest_l = create_chest("left", chest_l)

    return chest_r, chest_l, current_shulker - 1


def set_even_chest(
    schem: mcschematic.MCSchematic,
    chest_l: str,
    chest_r: str,
    shulker_count: int,
    x_offset: int,
):
    schem.setBlock((OFFSET_X_EVEN + x_offset, OFFSET_Y_EVEN, OFFSET_Z_EVEN), chest_l)

    schem.setBlock(
        (OFFSET_X_EVEN + x_offset + 1, OFFSET_Y_EVEN, OFFSET_Z_EVEN), chest_r
    )

    schem.placeStructure(
        STRUCT_DROPPERHOPPER_EVEN,
        (OFFSET_X_EVEN + x_offset, OFFSET_Y_EVEN - 1, OFFSET_Z_EVEN),
    )

    if shulker_count == 1:
        schem.placeStructure(
            STRUCT_DROPPERS_SINGLE_EVEN,
            (OFFSET_X_EVEN + x_offset, OFFSET_Y_EVEN + 1, OFFSET_Z_EVEN + 3),
        )
    else:
        schem.placeStructure(
            STRUCT_DROPPERS_DOUBLE_EVEN,
            (OFFSET_X_EVEN + x_offset, OFFSET_Y_EVEN + 1, OFFSET_Z_EVEN + 3),
        )


def set_odd_chest(
    schem: mcschematic.MCSchematic,
    chest_l: str,
    chest_r: str,
    shulker_count: int,
    x_offset: int,
):
    schem.setBlock((OFFSET_X_ODD + x_offset, OFFSET_Y_ODD, OFFSET_Z_ODD), chest_l)

    schem.setBlock((OFFSET_X_ODD + x_offset + 1, OFFSET_Y_ODD, OFFSET_Z_ODD), chest_r)

    schem.placeStructure(
        STRUCT_DROPPERHOPPER_ODD,
        (OFFSET_X_ODD + x_offset, OFFSET_Y_ODD - 1, OFFSET_Z_ODD),
    )

    if shulker_count == 1:
        schem.placeStructure(
            STRUCT_DROPPERS_SINGLE_ODD,
            (OFFSET_X_ODD + x_offset, OFFSET_Y_ODD + 1, OFFSET_Z_ODD - 3),
        )
    else:
        schem.placeStructure(
            STRUCT_DROPPERS_DOUBLE_ODD,
            (OFFSET_X_ODD + x_offset, OFFSET_Y_ODD + 1, OFFSET_Z_ODD - 3),
        )


def generate_schematic(grid: list[list[int]]):
    initialize_structures()

    grid_even, grid_odd = split_grid(grid)
    # print_grid(grid_even)
    # print_grid(grid_odd)

    (
        even_patterns_0,
        even_patterns_1,
        even_patterns_2,
        even_patterns_3,
        even_patterns_4,
    ) = extract_patterns(grid_even)
    (
        odd_patterns_0,
        odd_patterns_1,
        odd_patterns_2,
        odd_patterns_3,
        odd_patterns_4,
    ) = extract_patterns(grid_odd)
    # print(even_patterns_0)
    # print(even_patterns_1)

    even_chest_0_l, even_chest_0_r, even_chest_0_count = build_chests_from_patterns(
        even_patterns_0
    )
    even_chest_1_l, even_chest_1_r, even_chest_1_count = build_chests_from_patterns(
        even_patterns_1
    )
    even_chest_2_l, even_chest_2_r, even_chest_2_count = build_chests_from_patterns(
        even_patterns_2
    )
    even_chest_3_l, even_chest_3_r, even_chest_3_count = build_chests_from_patterns(
        even_patterns_3
    )
    even_chest_4_l, even_chest_4_r, even_chest_4_count = build_chests_from_patterns(
        even_patterns_4
    )
    # print(even_chest_0_l)
    # print(even_chest_0_r)

    odd_chest_0_l, odd_chest_0_r, odd_chest_0_count = build_chests_from_patterns(
        odd_patterns_0
    )
    odd_chest_1_l, odd_chest_1_r, odd_chest_1_count = build_chests_from_patterns(
        odd_patterns_1
    )
    odd_chest_2_l, odd_chest_2_r, odd_chest_2_count = build_chests_from_patterns(
        odd_patterns_2
    )
    odd_chest_3_l, odd_chest_3_r, odd_chest_3_count = build_chests_from_patterns(
        odd_patterns_3
    )
    odd_chest_4_l, odd_chest_4_r, odd_chest_4_count = build_chests_from_patterns(
        odd_patterns_4
    )

    schem = mcschematic.MCSchematic()
    set_even_chest(schem, even_chest_0_l, even_chest_0_r, even_chest_0_count, 0)
    set_even_chest(schem, even_chest_1_l, even_chest_1_r, even_chest_1_count, 4)
    set_even_chest(schem, even_chest_2_l, even_chest_2_r, even_chest_2_count, 8)
    set_even_chest(schem, even_chest_3_l, even_chest_3_r, even_chest_3_count, 12)
    set_even_chest(schem, even_chest_4_l, even_chest_4_r, even_chest_4_count, 16)

    set_odd_chest(schem, odd_chest_0_l, odd_chest_0_r, odd_chest_0_count, 0)
    set_odd_chest(schem, odd_chest_1_l, odd_chest_1_r, odd_chest_1_count, 4)
    set_odd_chest(schem, odd_chest_2_l, odd_chest_2_r, odd_chest_2_count, 8)
    set_odd_chest(schem, odd_chest_3_l, odd_chest_3_r, odd_chest_3_count, 12)
    set_odd_chest(schem, odd_chest_4_l, odd_chest_4_r, odd_chest_4_count, 16)

    return schem
