# 🗺️ The Minimap Mod for SnowRunner

[![Platform](https://img.shields.io/badge/platform-Windows%20x64-blue)](#)
[![Tech](https://img.shields.io/badge/tech-C%2B%2B%20%7C%20DX11%20%7C%20ImGui-green)](#)
[![Input](https://img.shields.io/badge/input-Keyboard%20%7C%20Gamepad-orange)](#)

## Windows PC compatibility

Tested on Steam Hotfix 44.2 (build 26218478) with Ultimate ASI Loader 8.5.0 and SMT installed. SnowMap initialized the overlay, loaded the map for `level_ru_02_02` and drew the live truck marker. The three Season 19 map images were available from the map service. To check alignment in another region, stop at a recognizable junction, compare the truck with the in-game map, then turn and check the heading again.

## 📥 Installation

Close SnowRunner and extract the download to a separate folder. Run [install_minimap.bat](install_minimap.bat) and choose Steam, Epic Games or a custom location. You can also pass your game folder or the folder containing `SnowRunner.exe` directly.

```bat
install_minimap.bat "D:\SteamLibrary\steamapps\common\SnowRunner"
```

The installer copies `SnowMap.asi` and `SnowMap\blips.png` to the game's `Sources\Bin` directory. It installs default settings in `SnowMap\options.json` on the first run and keeps your settings on updates. Your extracted package and other `.asi` files stay in place.

The bundled `dinput8.dll` loads SnowMap when there is no existing ASI loader. The installer reuses an existing copy of the bundled loader or a recognized Ultimate ASI Loader. If it finds an unfamiliar `dinput8.dll`, it stops before copying any mod files. For manual installation with that DLL, confirm it loads `SnowMap.asi` from `Sources\Bin` and keep it when copying the mod files.

The installer prepares the original map symbols from the game’s own `preload\paks\client\gfx.pak` before updating the mod. It uses the bundled `tools\build_game_icons\build_game_icons.exe`, so neither Python nor internet access is required. If preparation fails, the installer stops before copying the mod files.

To rebuild just the symbols, run the following command from the extracted download folder. Adjust the two paths for your installation.

```powershell
tools\build_game_icons\build_game_icons.exe --prepare "D:\SteamLibrary\steamapps\common\SnowRunner\preload\paks\client\gfx.pak" "D:\SteamLibrary\steamapps\common\SnowRunner\Sources\Bin\SnowMap\cache"
```

### Building the icon generator

The executable is not stored in the repository. Build it with Python 3.14 from the repository root, then include the whole `tools\build_game_icons` folder in the release ZIP:

```powershell
py -3.14 -m pip install pillow==12.2.0 prespyc==0.3.0 resvg-py==0.5.0 xxhash==4.1.0 pyinstaller
py -3.14 -m PyInstaller --onedir --clean --noconfirm --name build_game_icons --distpath tools --workpath build --specpath build --collect-all prespyc --collect-all resvg_py tools\build_game_icons.py
```

Without the executable, the installer falls back to Python 3.13 or 3.14 and `tools\build_game_icons.py`, which installs its libraries in `%LOCALAPPDATA%\SnowMap\tools` on first use.

Launch SnowRunner and leave the garage. The first download of a map requires internet access.

---

## 🕹️ Controls (Default)

| Key | Action |
| --- | --- |
| `F5` | Show or hide the minimap |
| `F6` | Reload the configuration from disk |
| `F7` | Open or close SnowMap settings |
| `F8` | Refresh the game route |
| `Shift+F8` | Place a manual pin at the truck |
| `+` / `-` | Zoom in or out |

*(All keys and buttons can be remapped in `SnowMap/options.json`).*

Open **F7 > Map layout** to choose a corner, set the horizontal and vertical inset, and resize the minimap. Choose **North up (rotating arrow)** for a fixed map or **Truck up (rotating map)** to keep the truck pointing up. Layout changes, icon filters, minimap visibility and zoom save automatically in `SnowMap/options.json`. You can close F7 immediately. Use **F6** after editing the file by hand.

Under **F7 > Map icons**, **Show map icons** controls the marker layer. The group switches cover garages, repair stations, fuel stations, tasks, contract sites, contests, watchtowers, gateways, warehouses, trailer stores, upgrades, logging sites, and cargo and production sites. SnowMap reads locations from the installed level data and uses map symbols from your copy of the game. A switch controls the locations and symbol variants in its group. Static site visibility is independent of mission progress.

**Show game route** displays the ordered targets from the world map. On Steam build 26218478 the minimap checks the live game route ten times per second while enabled. Adding, moving or removing a target is picked up on the next successful read. **F7 > Waypoints** shows the route source and distance to each target. **F8** requests an immediate refresh. When the live route is unavailable at level entry, SnowMap can read the Steam save. **Fallback save slot** selects that file. Saved routes reflect changes when the game writes the slot.

**Shift+F8** places an immediate manual pin at the truck. **Manual waypoint pins** toggles those pins separately. Under **F7 > Waypoints**, **Clear manual pins** removes them. Manual pins are cleared on a level change.

---

## ⚠️ Antivirus & False Positives

Because this mod uses a proxy DLL (dinput8.dll), reads the game's RAM to track your truck, and connects to the internet to download the map, Windows Defender or your Antivirus may flag it as a virus (e.g., GameHack or Trojan). <br>
This is a 100% False Positive. <br>
To install it, you may need to add the SnowRunner Bin folder to your Antivirus exceptions/exclusions.

How to add the game folder to Windows Defender Exclusions:

    1. Open your Start Menu and search for Windows Security.

    2. Click on Virus & threat protection.

    3. Under Virus & threat protection settings, click on Manage settings.

    4. Scroll down to the Exclusions section and click Add or remove exclusions.

    5. Click the + Add an exclusion button and select Folder.

    6. Navigate to your SnowRunner Binaries folder and select it: (e.g., C:\Program Files (x86)\Steam\steamapps\common\SnowRunner\Sources\Bin)

    7. Run the installer from the extracted download folder as described above.
