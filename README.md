# Deadline Manager

A comfortable desktop app for keeping track of assignments, tests, meetings, and
anything else with a date. Three linked dashboards keep everything in view:

- **Timeline**: hierarchical deadline bars (Overdue --> Today --> Tomorrow -->
  This week --> Later), each with a live countdown and a thick remaining-time bar
  that drains as the due moment approaches.
- **Calendar**: a month grid with color-coded deadline chips, a day detail
  panel, and quick add/edit/delete actions.
- **Notes**: a simple notepad with a list of notes you can create, switch
  between, and edit. Changes save automatically.

Built with Python and PyQt6. All data stays on this computer in a local SQLite
database.

## Features

- Title, optional description, category, priority, due date, optional time, and
  all-day deadlines.
- Color-coded categories: Assignment, Test, Meeting, Personal, Other.
- Countdowns update every 30 seconds and move through on-track, soon, urgent,
  and overdue states.
- Edit or delete any entry from the timeline or the calendar.
- Mark entries done; completed entries collapse into their own section and can
  be reopened.
- Search across titles and descriptions, and filter by category.
- Calendar navigation, "Today", double-click a day to add an entry, and click a
  chip to edit it.
- Notes tab with a note list, an auto-saving editor, delete, pinning, and
  up/down reordering. Pinned notes stay at the top and can be reordered among
  themselves.
- Click the note icon on a deadline card to jump straight to its linked note.
- Click the subtask counter on a deadline card to tick items off in a checklist
  without opening the full editor.
- Light and dark themes, remembered between launches.
- Only one copy runs at a time. Launching the app again brings the existing
  window to the front instead of leaving another background process behind.
- **Start with Windows** toggle in the top bar (also in Settings), stored as a
  per-user Windows startup entry (no administrator rights required).
- Remembers window size and the dashboard shown at launch.
- Keyboard shortcuts: `Ctrl+N` new deadline, `Ctrl+F` search, `Ctrl+1` timeline,
  `Ctrl+2` calendar, `Ctrl+3` notes, `Ctrl+R` refresh, `Ctrl+,` settings,
  `Esc` clear search.

## Run from source

Requires Windows with Python 3.12+ and PyQt6.

```bat
python -m pip install -r requirements.txt
```

Then either double-click **run.bat** or run:

```bat
python main.py
```

`run.bat` starts the app with `pythonw`, so no console window stays open.

## Build a standalone executable

The `.exe` is a compiled snapshot, not a live copy of the source. After
changing any Python or asset file, it must be rebuilt before the changes
appear in `dist`.

Double-click **build_exe.bat**. It installs PyInstaller if needed and produces:

```
dist\DeadlineManager\DeadlineManager.exe
```

It refuses to build while Deadline Manager is running, because Windows locks
the running `.exe`. Quit the app from the system tray first. When the build
finishes, the script launches the fresh build automatically so you are not
left looking at an older running copy.

The build uses PyInstaller's one-folder mode, so the app starts quickly
without unpacking the whole runtime every time. Keep the
`dist\DeadlineManager` folder intact and launch the `.exe` inside it.

The build bundles the icon and theme assets and needs no Python
installation. The Start with Windows toggle automatically points at the `.exe`
when the app is frozen, or at `pythonw.exe main.py` when running from source.

## Where your data lives

Deadlines and notes are stored at:

```
%APPDATA%\DeadlineManager\deadlines.db
```

Settings and window geometry are stored in the Windows registry under
`HKCU\Software\DeadlineManager\DeadlineManager`. Startup integration uses
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.

If you move the app to a new folder while Start with Windows is enabled, the
startup entry is repaired automatically the next time the app starts.

## Notes

- Closing the window hides the app in the notification area so reminders keep
  working. It does not open a second copy: launching Deadline Manager again
  restores the running window, and **Quit** in the tray menu exits completely
  and leaves no process behind.
- Each deadline card is compact, with a thick remaining-time bar as its main
  element. Bar colours run along a cold-to-hot spectrum: distant deadlines sit
  in muted blue and teal, move through green as they approach, then warm into
  amber, orange and red. The cool end is deliberately compressed and softened so
  long-range entries recede instead of competing with urgent ones. The time axis
  is logarithmic, so dates spread over months still receive clearly different
  colours, and each bar gets a unique tint and gradient so no two ever look
  identical. The bars share a scale based on the final seven days stretched to
  the farthest active deadline. The nearest entry therefore has the shortest bar
  and the farthest the longest, so the list reads like a staircase: whatever
  comes first is always at the top. Overdue entries show an empty red-tinted bar.
- The app does not need an internet connection and sends nothing off the device.
- To back up your deadlines, copy `deadlines.db` while the app is closed.

## Windows security note

The executable is unsigned, and the optional launch-at-sign-in feature writes a
normal per-user startup entry. Some antivirus products (Bitdefender, for
example) treat that combination as suspicious and may quarantine the app or its
source files. If that happens, restore the files from the antivirus quarantine
and add the app folder to its exclusions. The app only stores deadlines locally
and does not modify anything outside its own data folder and the startup entry.
