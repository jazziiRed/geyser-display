import base64
import io
from pathlib import Path
import re
import flet as ft
import tempfile

from PIL import Image, ImageDraw, ImageFont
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


class SquareToggle(ft.Container):
    def __init__(
        self,
        value: bool = False,
        size: int = 36,
        on_change=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._value = value
        self._hovered = False
        self.on_change = on_change

        self.width = size
        self.height = size
        self.border_radius = 0
        self.border = ft.Border.all(2, ft.Colors.WHITE)
        self.animate = ft.Animation(120, ft.AnimationCurve.EASE_OUT)
        self.on_hover = self._handle_hover
        self.on_click = self._handle_click

        self._sync_appearance()

    @property
    def value(self) -> bool:
        return self._value

    @value.setter
    def value(self, new_value: bool):
        self._value = bool(new_value)
        self._sync_appearance()

    def _sync_appearance(self):
        if self._value:
            self.bgcolor = ft.Colors.WHITE
        elif self._hovered:
            self.bgcolor = ft.Colors.with_opacity(0.25, ft.Colors.WHITE)
        else:
            self.bgcolor = ft.Colors.TRANSPARENT

    def _handle_hover(self, e: ft.Event[ft.Container]):
        self._hovered = bool(e.data)
        self._sync_appearance()
        self.update()

    def _handle_click(self, e: ft.Event[ft.Container]):
        self.value = not self._value
        self.update()
        if self.on_change:
            self.on_change(self)


def load_font(size: int = 11) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    BASE_DIR = Path(__file__).resolve().parent
    LOCAL_FONT_PATH = BASE_DIR / "assets" / "fonts" / "DepartureMono-Regular.otf"

    if LOCAL_FONT_PATH.exists():
        return ImageFont.truetype(str(LOCAL_FONT_PATH), size=size)

    import js  # type: ignore

    worker_url = str(js.self.location.href)
    base_url = worker_url.rsplit("/", 1)[0]
    font_url = f"{base_url}/fonts/DepartureMono-Regular.otf"

    req = js.XMLHttpRequest.new()
    req.open("GET", font_url, False)
    req.responseType = "arraybuffer"
    req.send(None)

    if req.status != 200:
        raise RuntimeError(f"Failed to load font from {font_url}: HTTP {req.status}")

    raw_bytes = bytes(req.response.to_py())
    return ImageFont.truetype(io.BytesIO(raw_bytes), size=size)


def letter_to_pixel_grid(letter: str, size=(5, 14)):
    img = Image.new("1", size, color=0)
    draw = ImageDraw.Draw(img)

    font = load_font()

    draw.text((size[0] / 2, size[1] / 2), letter, fill=1, font=font, anchor="mm")

    grid = []
    for y in range(size[1]):
        row = []
        for x in range(size[0]):
            pixel_value = img.getpixel((x, y))
            row.append(pixel_value)
        grid.append(row)

    return grid


def trim_grid(grid: list):
    top_row = -1
    bottom_row = -1
    for index, row in enumerate(grid):
        if row != [0, 0, 0, 0, 0] and top_row == bottom_row == -1:
            top_row = bottom_row = index
        elif row != [0, 0, 0, 0, 0]:
            bottom_row = index

    return grid[top_row : bottom_row + 1] if top_row != -1 else grid[:2]


def create_msg_grid(msg: str) -> list[list[int]]:
    grid = []
    for char in msg:
        char_matrix = letter_to_pixel_grid(char)
        trimmed_matrix = trim_grid(char_matrix)
        for row in trimmed_matrix:
            grid.append(row)
        grid.append([0] * 5)

    if len(grid) > 0:
        grid.pop()

    return grid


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


def print_grid(grid: list[list[int]]):
    for row in grid:
        print("".join(["█" if pixel else "_" for pixel in row]))


def main(page: ft.Page):
    page.title = "Geyser Display"
    page.fonts = {"Departure": "fonts/DepartureMono-Regular.otf"}
    page.dark_theme = ft.Theme(
        font_family="Departure",
        color_scheme_seed=ft.Colors.RED_300,
    )
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#691F1A"

    save_file_dialog = ft.FilePicker()

    square_count = 0
    current_tab = 0

    def grid_on_change(clicked_square: SquareToggle):
        nonlocal square_count
        if clicked_square.value == True:
            square_count += 1
        else:
            square_count -= 1

        if square_count == 0:
            download_button.disabled = True
            trim_button.disabled = True
        else:
            download_button.disabled = False
            trim_button.disabled = False

        download_button.update()
        trim_button.update()

    def make_row(values: list[int] = [0, 0, 0, 0, 0]) -> ft.Row:
        nonlocal square_count
        square_count += values.count(1)
        return ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=-2,
            controls=[
                SquareToggle(value=bool(value), on_change=grid_on_change)
                for value in values
            ],
        )

    def add_ten_rows():
        grid_column.controls.extend(make_row() for _ in range(10))
        grid_column.update()

    def reset_grid():
        nonlocal square_count
        square_count = 0
        grid_column.controls = []
        add_ten_rows()
        download_button.disabled = True
        trim_button.disabled = True
        download_button.update()
        trim_button.update()

    def populate_grid_from_text():
        nonlocal square_count
        square_count = 0
        msg = text_input.value or ""
        grid = create_msg_grid(msg)

        grid_column.controls = []
        for row in grid:
            grid_column.controls.append(make_row(row))

        trim_button.disabled = False
        download_button.disabled = False

        grid_column.update()
        trim_button.update()
        download_button.update()

    def trim_custom_grid():
        while True and len(grid_column.controls) > 0:
            last_row: ft.Row = grid_column.controls[-1]  # type: ignore
            for pixel in last_row.controls:
                if pixel.value == True:  # type: ignore
                    return
            grid_column.controls.pop()

    def close_error(e):
        error_box.visible = False
        error_box.update()

    def show_error(message: str):
        error_text.value = message
        error_box.visible = True
        error_box.update()

    def text_on_change(e):
        if "\n" in e.control.value or "\r" in e.control.value:
            e.control.value = e.control.value.replace("\r", "").replace("\n", "")
            e.control.update()
        download_button.disabled = not bool(e.control.value.strip())
        download_button.update()

    def tab_on_change(e: ft.Event[ft.Tabs]):
        nonlocal square_count
        nonlocal current_tab
        current_tab = e.control.selected_index
        if e.control.selected_index == 0:
            active_tab_body.content = text_input
            download_button.disabled = not bool(text_input.value.strip())
        else:
            active_tab_body.content = custom_input
            if square_count == 0:
                download_button.disabled = True
                trim_button.disabled = True
            else:
                download_button.disabled = False
                trim_button.disabled = False

            populate_from_textbox_button.disabled = not bool(text_input.value.strip())

        active_tab_body.update()
        download_button.update()
        populate_from_textbox_button.update()
        trim_button.update()

    def read_grid_state() -> list[list[int]]:
        state: list[list[int]] = []
        trim_custom_grid()
        for row in grid_column.controls:
            if isinstance(row, ft.Row):
                row_state = [
                    int(cell.value)
                    for cell in row.controls
                    if isinstance(cell, SquareToggle)
                ]
                state.append(row_state)
        return state

    async def download_click(e):
        try:
            grid: list[list[int]] = []
            schem_file_name = ""

            if current_tab == 0:
                msg = text_input.value or ""
                schem_file_name = re.sub(r"[^a-zA-Z0-9]", "", msg.lower())[:10]
                grid = create_msg_grid(msg)
            else:
                schem_file_name = "geyser_display"
                grid = read_grid_state()

            schem = generate_schematic(grid)

            with tempfile.TemporaryDirectory() as temp_dir:
                schem.save(
                    temp_dir,
                    schem_file_name,
                    mcschematic.Version.JE_1_21,
                )
                file_path = Path(temp_dir) / (schem_file_name + ".schem")
                schem_bytes = file_path.read_bytes()

            await save_file_dialog.save_file(
                file_name=schem_file_name + ".schem",
                src_bytes=schem_bytes,
            )
        except StringLengthError as e:
            show_error("String too long")

    text_input = ft.TextField(
        label="Enter text",
        multiline=True,
        min_lines=3,
        width=float("inf"),
        border=ft.OutlineInputBorder(
            border_radius=10, side=ft.BorderSide(color=ft.Colors.OUTLINE)
        ),
    )

    grid_column = ft.Column(
        spacing=-2,
        expand=True,
        controls=[make_row() for _ in range(10)],
    )

    populate_from_textbox_button = ft.Button(
        content="Populate from Textbox",
        on_click=populate_grid_from_text,
    )
    reset_grid_button = ft.Button(content="Reset Grid", on_click=reset_grid)
    add_ten_rows_button = ft.Button(content="+10 Rows", on_click=add_ten_rows)
    trim_button = ft.Button(content="Trim", on_click=trim_custom_grid)

    custom_input = ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=15,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    populate_from_textbox_button,
                    reset_grid_button,
                ],
            ),
            grid_column,
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    add_ten_rows_button,
                    trim_button,
                ],
            ),
        ],
    )

    active_tab_body = ft.Container(
        max_width=800,
        padding=ft.Padding.symmetric(horizontal=10),
        content=text_input,
    )

    download_button = ft.Button(
        content="Download",
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
        height=50,
        disabled=True,
    )

    error_text = ft.Text(
        value="Something went wrong.",
        color=ft.Colors.ON_ERROR_CONTAINER,
        expand=True,
    )

    error_box = ft.Container(
        visible=False,
        max_width=800,
        padding=ft.Padding.symmetric(horizontal=10),
        content=ft.Container(
            bgcolor=ft.Colors.ERROR_CONTAINER,
            border=ft.Border.all(1, ft.Colors.ERROR),
            border_radius=10,
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.ERROR_OUTLINE, color=ft.Colors.ERROR),
                    error_text,
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_color=ft.Colors.ON_ERROR_CONTAINER,
                        icon_size=18,
                        tooltip="Dismiss",
                        on_click=close_error,
                    ),
                ],
            ),
        ),
    )

    text_input.on_change = text_on_change
    download_button.on_click = download_click

    explanation = ft.Markdown(
        value="""
This tool takes whatever you type into the text box above and generates a `.schem` file that can be pasted directly into the Geyser Display.
You can also use the **Custom Input** tab to manually enter a custom image.
You must have the **worldedit** mod installed to paste it into your world.

### Directions
1. Type your string into the text box above. Alternatively, go to the **Custom Input** tab to manually enter any image you want.
2. Click the **Download** button.
3. Copy the downloaded `.schem` file into the schematics folder in your file system. [See this guide](https://madelinemiller.dev/blog/use-schematics-worldedit/) for help on how to use worldedit and where to find your schematics folder.
4. In the world download, stand on the **center target block** where the smoke comes out and run
   ```
   //schem load {schem name here}
   //paste -a
   ```
   _*the **-a** is VERY important, as it ignores air when pasting_

5. Activate and enjoy :)
    """,
        selectable=True,
        extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
        auto_follow_links=True,
        md_style_sheet=ft.MarkdownStyleSheet(
            list_indent=32,
            code_text_style=ft.TextStyle(
                font_family="Departure",
                color="#FFFFFF",
                bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.PRIMARY),
            ),
        ),
        code_style_sheet=ft.MarkdownStyleSheet(
            code_text_style=ft.TextStyle(font_family="Departure", color="#FFFFFF")
        ),
    )

    tile_border = ft.RoundedRectangleBorder(
        radius=10,
        side=ft.BorderSide(width=1, color=ft.Colors.OUTLINE),
    )

    explanation_expansion = ft.Container(
        max_width=800,
        padding=ft.Padding.symmetric(horizontal=10),
        content=ft.ExpansionTile(
            title="Explanation",
            controls=[explanation],
            affinity=ft.TileAffinity.LEADING,
            controls_padding=10,
            shape=tile_border,
            collapsed_shape=tile_border,
        ),
    )

    column = ft.Column(
        spacing=15,
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Text(
                value="Geyser Display Schematic Generator",
                theme_style=ft.TextThemeStyle.TITLE_LARGE,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Tabs(
                length=2,
                max_width=800,
                content=ft.Column(
                    expand=True,
                    controls=[
                        ft.TabBar(
                            tabs=[
                                ft.Tab(label="Text Input"),
                                ft.Tab(label="Custom Input"),
                            ]
                        ),
                    ],
                ),
                on_change=tab_on_change,
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                content=active_tab_body,
            ),
            error_box,
            download_button,
            explanation_expansion,
        ],
    )

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Container(
                content=column,
                alignment=ft.Alignment.CENTER,
            ),
        )
    )


ft.run(main)
