"""Programmes connus. Les noms de fichiers sont en minuscules.

Pour corriger la détection chez tout le monde, c'est ici : un programme compté à tort va dans IGNORES,
un jeu qui n'est pas reconnu va dans JEUX.
"""
import re


def _noms(texte):
    """« a.exe b c.exe » -> {"a.exe", "b c.exe"} (un nom de fichier peut contenir des espaces)."""
    return set(re.findall(r"\S.*?\.exe(?=\s|$)", texte))


# Jamais des jeux, même en plein écran
IGNORES = _noms("""
lightshot.exe sharex.exe greenshot.exe gyazo.exe gyazowin.exe gyazoreplay.exe snippingtool.exe screenclippinghost.exe
screensketch.exe flameshot.exe picpick.exe snagit32.exe snagiteditor.exe snagitcapture.exe screenpresso.exe
monosnap.exe ksnip.exe screentogif.exe licecap.exe zoomit.exe zoomit64.exe powertoys.exe
powertoys.screenruler.exe powertoys.powerocr.exe powertoys.colorpickerui.exe

obs64.exe obs32.exe streamlabs obs.exe streamlabs.exe xsplit.core.exe medal.exe medalencoder.exe outplayed.exe
insightscapture.exe insights.exe insights-capture.exe overwolf.exe overwolfbrowser.exe bandicam.exe bdcam.exe
action.exe fraps.exe nvidia share.exe nvidia app.exe nvidia overlay.exe nvcplui.exe nvsphelper64.exe geforcenow.exe
radeonsoftware.exe amdrsserv.exe gamebar.exe gamebarftserver.exe xboxgamebarwidgets.exe steelseriesgg.exe

chrome.exe msedge.exe firefox.exe opera.exe opera_gx.exe brave.exe vivaldi.exe arc.exe zen.exe librewolf.exe
waterfox.exe iexplore.exe thorium.exe floorp.exe chromium.exe tor.exe duckduckgo.exe msedgewebview2.exe comet.exe

steam.exe steamwebhelper.exe epicgameslauncher.exe epicwebhelper.exe riotclientux.exe riotclientuxrender.exe
riotclientservices.exe riot client.exe leagueclient.exe leagueclientux.exe leagueclientuxrender.exe battle.net.exe
blizzard battle.net.exe agent.exe galaxyclient.exe gog galaxy.exe eadesktop.exe ealauncher.exe origin.exe upc.exe
ubisoftconnect.exe uplay.exe uplaywebcore.exe xboxpcapp.exe xboxapp.exe playnite.desktopapp.exe
playnite.fullscreenapp.exe rockstarservice.exe launcher.exe launcherpatcher.exe socialclubhelper.exe amazon games.exe
itch.exe heroic.exe hydra.exe hydralauncher.exe minecraftlauncher.exe prismlauncher.exe curseforge.exe modrinth app.exe
multimc.exe lunarclient.exe robloxplayerlauncher.exe robloxstudiobeta.exe faceitclient.exe vortex.exe
modorganizer.exe r2modman.exe thunderstore mod manager.exe hoyoplay.exe nexusmods.app.exe runeforge.exe
cslol-manager.exe reyengine.exe hacksaw.exe blitz.exe porofessor.exe mobalytics.exe tracker.exe

discord.exe discordptb.exe discordcanary.exe vesktop.exe teamspeak.exe ts3client_win64.exe mumble.exe slack.exe
teams.exe ms-teams.exe skype.exe zoom.exe whatsapp.exe whatsapp.root.exe telegram.exe signal.exe messenger.exe
guilded.exe thunderbird.exe outlook.exe olk.exe hxoutlook.exe

spotify.exe vlc.exe mpc-hc64.exe mpc-hc.exe mpc-be64.exe mpv.exe potplayermini64.exe potplayermini.exe itunes.exe
applemusic.exe wmplayer.exe microsoft.media.player.exe video.ui.exe photos.exe microsoft.photos.exe plex.exe
plex htpc.exe kodi.exe stremio.exe netflix.exe deezer.exe tidal.exe foobar2000.exe jellyfinmediaplayer.exe
imageglass.exe irfanview.exe i_view64.exe

winword.exe excel.exe powerpnt.exe onenote.exe msaccess.exe mspub.exe visio.exe soffice.exe acrobat.exe
acrord32.exe sumatrapdf.exe foxitpdfreader.exe notion.exe obsidian.exe notepad.exe notepad++.exe wordpad.exe
evernote.exe trello.exe todoist.exe claude.exe chatgpt.exe

code.exe code - insiders.exe cursor.exe windsurf.exe devenv.exe rider64.exe idea64.exe pycharm64.exe webstorm64.exe
clion64.exe studio64.exe sublime_text.exe atom.exe zed.exe windowsterminal.exe cmd.exe powershell.exe pwsh.exe
conhost.exe openconsole.exe wsl.exe wezterm-gui.exe alacritty.exe git-bash.exe mintty.exe githubdesktop.exe fork.exe
gitkraken.exe postman.exe docker desktop.exe python.exe pythonw.exe py.exe node.exe java.exe dbeaver.exe hxd.exe
unity.exe unity hub.exe unrealeditor.exe ue4editor.exe godot.exe gamemaker.exe

photoshop.exe illustrator.exe indesign.exe afterfx.exe adobe premiere pro.exe premiere.exe lightroom.exe audition.exe
adobe media encoder.exe creative cloud.exe figma.exe canva.exe blender.exe gimp.exe gimp-2.10.exe krita.exe
paintdotnet.exe mspaint.exe clipstudiopaint.exe clipstudio.exe aseprite.exe inkscape.exe davinciresolve.exe resolve.exe
vegas180.exe vegas200.exe capcut.exe filmora.exe handbrake.exe audacity.exe fl64.exe fl.exe ableton live 11 suite.exe
ableton live 12 suite.exe reaper.exe cubase13.exe vocaloid6.exe voicemeeter.exe voicemeeterpro.exe voicemeeter8.exe
voicemeeter8x64.exe voicemod.exe soundpad.exe

lghub.exe lghub_agent.exe razer synapse 3.exe razer synapse.exe razercortex.exe rzsynapse.exe icue.exe
armourycrate.exe msi center.exe msiafterburner.exe rtss.exe hwinfo64.exe cpuz.exe cpuz_x64.exe gpu-z.exe
crystaldiskinfo64.exe crystaldiskmark64.exe aida64.exe furmark.exe fancontrol.exe signalrgb.exe openrgb.exe
rivatuner.exe ds4windows.exe rewasd.exe autohotkey.exe autohotkey64.exe autohotkeyu64.exe joytokey.exe

explorer.exe searchhost.exe searchapp.exe startmenuexperiencehost.exe shellexperiencehost.exe shellhost.exe
lockapp.exe logonui.exe textinputhost.exe systemsettings.exe taskmgr.exe regedit.exe mmc.exe control.exe consent.exe
credentialuibroker.exe pickerhost.exe openwith.exe rundll32.exe dwm.exe sihost.exe ctfmon.exe osk.exe magnify.exe
calculatorapp.exe calculator.exe calc.exe windowsstore.exe winstore.app.exe microsoft.windows.photos.exe
widgets.exe widgetboard.exe phoneexperiencehost.exe yourphone.exe securityhealthsystray.exe sechealthui.exe
windowssandboxclient.exe mstsc.exe msrdc.exe anydesk.exe teamviewer.exe parsecd.exe rustdesk.exe vmware.exe vmplayer.exe
virtualbox.exe virtualboxvm.exe vmconnect.exe

7zfm.exe 7zg.exe winrar.exe peazip.exe qbittorrent.exe utorrent.exe bittorrent.exe deluge.exe filezilla.exe
winscp.exe putty.exe everything.exe wiztree64.exe treesize.exe totalcmd64.exe onedrive.exe dropbox.exe
googledrivefs.exe 1password.exe bitwarden.exe keepassxc.exe keepass.exe nordvpn.exe protonvpn.exe expressvpn.exe
malwarebytes.exe mbam.exe ccleaner64.exe revouninpro.exe

wallpaper32.exe wallpaper64.exe wallpaperengine.exe lively.exe rainmeter.exe fences.exe translucenttb.exe
losslessscaling.exe borderlessgaming.exe displayfusion.exe vtube studio.exe steamvr.exe vrmonitor.exe vrserver.exe
vrcompositor.exe hmd.exe lightapm.exe
""")

# Morceaux de nom qui trahissent un utilitaire (installeur, mise à jour, rapport de plantage…)
UTILITAIRES = ("setup", "install", "uninst", "unins0", "updater", "update.exe", "crashreport", "crashhandler",
               "crashpad", "crashsender", "crashclient", "bugreport", "launcher", "redist", "helper", "easyanticheat",
               "beservice", "vc_red", "dxsetup", "configtool")

# Outils vendus sur Steam et compagnie : rangés avec les jeux sur le disque, mais ce n'en sont pas
DOSSIERS_OUTILS = ("wallpaper_engine", "steamvr", "steamworks shared", "steamworks common redistributables", "blender",
                   "obs studio", "soundpad", "aseprite", "lossless scaling", "borderless gaming", "vtube studio",
                   "voicemod", "krita", "godot engine", "gamemaker", "rpg maker", "proton ", "steamlinuxruntime",
                   "unrealengine", "ue_4", "ue_5", "3dmark", "displayfusion", "desktop mate", "fl studio", "dsx")

# Jeux reconnus par leur nom de fichier, avec le nom à afficher
JEUX = {
    "league of legends.exe": "League of Legends", "valorant-win64-shipping.exe": "VALORANT",
    "cs2.exe": "Counter-Strike 2", "csgo.exe": "CS:GO", "dota2.exe": "Dota 2",
    "robloxplayerbeta.exe": "Roblox", "minecraft.windows.exe": "Minecraft", "osu!.exe": "osu!",
    "fortniteclient-win64-shipping.exe": "Fortnite", "r5apex.exe": "Apex Legends", "r5apex_dx12.exe": "Apex Legends",
    "overwatch.exe": "Overwatch 2", "rocketleague.exe": "Rocket League", "rainbowsix.exe": "Rainbow Six Siege",
    "rainbowsix_vulkan.exe": "Rainbow Six Siege", "rainbowsix_dx12.exe": "Rainbow Six Siege",
    "gta5.exe": "GTA V", "gta5_enhanced.exe": "GTA V", "rdr2.exe": "Red Dead Redemption 2",
    "deadbydaylight-win64-shipping.exe": "Dead by Daylight", "deadbydaylight-egs-shipping.exe": "Dead by Daylight",
    "ultrakill.exe": "ULTRAKILL", "eldenring.exe": "Elden Ring", "nightreign.exe": "Elden Ring Nightreign",
    "ts4_x64.exe": "The Sims 4", "ts4_dx9_x64.exe": "The Sims 4", "factorio.exe": "Factorio",
    "divamegamix.exe": "Project DIVA Mega Mix+", "genshinimpact.exe": "Genshin Impact", "starrail.exe": "Honkai: Star Rail",
    "zenlesszonezero.exe": "Zenless Zone Zero", "wuthering waves.exe": "Wuthering Waves",
    "client-win64-shipping.exe": "Wuthering Waves", "marvel-win64-shipping.exe": "Marvel Rivals",
    "escapefromtarkov.exe": "Escape from Tarkov", "rustclient.exe": "Rust", "warframe.x64.exe": "Warframe",
    "destiny2.exe": "Destiny 2", "wow.exe": "World of Warcraft", "wowclassic.exe": "World of Warcraft Classic",
    "ffxiv_dx11.exe": "Final Fantasy XIV", "starcraft ii.exe": "StarCraft II", "sc2_x64.exe": "StarCraft II",
    "aoe2de_s.exe": "Age of Empires II", "aoe2de.exe": "Age of Empires II", "aoe4.exe": "Age of Empires IV",
    "hearthstone.exe": "Hearthstone", "diablo iv.exe": "Diablo IV", "geometrydash.exe": "Geometry Dash",
    "blackops3.exe": "Black Ops 3", "cod.exe": "Call of Duty", "fc25.exe": "EA SPORTS FC 25",
    "fc26.exe": "EA SPORTS FC 26", "forzahorizon5.exe": "Forza Horizon 5", "forzahorizon6.exe": "Forza Horizon 6",
    # Émulateurs : c'est bien là qu'on joue
    "pcsx2-qt.exe": "PCSX2", "pcsx2.exe": "PCSX2", "rpcs3.exe": "RPCS3", "shadps4.exe": "shadPS4",
    "dolphin.exe": "Dolphin", "cemu.exe": "Cemu", "ryujinx.exe": "Ryujinx", "yuzu.exe": "yuzu", "eden.exe": "Eden",
    "citra-qt.exe": "Citra", "azahar.exe": "Azahar", "melonds.exe": "melonDS", "desmume.exe": "DeSmuME",
    "retroarch.exe": "RetroArch", "ppssppwindows64.exe": "PPSSPP", "ppssppwindows.exe": "PPSSPP",
    "duckstation-qt-x64-releaseltcg.exe": "DuckStation", "xenia.exe": "Xenia", "xenia_canary.exe": "Xenia",
    "mgba.exe": "mGBA", "visualboyadvance-m.exe": "VisualBoyAdvance", "hd-player.exe": "BlueStacks",
    "dnplayer.exe": "LDPlayer", "nox.exe": "NoxPlayer", "memu.exe": "MEmu", "mumuplayer.exe": "MuMu Player",
}

# Dossiers où l'on n'installe que des jeux (secours quand les bibliothèques n'ont pas pu être lues)
DOSSIERS_JEUX = ("\\steamapps\\common\\", "\\riot games\\", "\\epic games\\", "\\gog games\\", "\\gog galaxy\\games\\",
                 "\\ea games\\", "\\origin games\\", "\\ubisoft game launcher\\games\\", "\\xboxgames\\",
                 "\\amazon games\\library\\", "\\rockstar games\\", "\\games\\", "\\jeux\\", "\\hoyoplay\\games\\",
                 "\\roblox\\versions\\", "\\itch\\apps\\")
