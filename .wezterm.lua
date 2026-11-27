local wezterm = require 'wezterm'
local act = wezterm.action
local config = wezterm.config_builder()

config.color_scheme = 'Afterglow'
config.font_size = 10

-- Set leader key to Ctrl + Shift + Space (or Ctrl + a, Alt + a, etc.)
config.leader = {
  key = 'b',
  mods = 'SUPER',
  -- Optional: timeout in milliseconds to wait for the next keypress
  timeout_milliseconds = 1000,
}


config.keys = {
  -- Delete word backwards with Option+Backspace (sends Ctrl+W)
  {
    key = 'Backspace',
    mods = 'OPT',
    action = act.SendKey { key = 'w', mods = 'CTRL' },
  },
  -- Delete entire line backwards with Cmd+Backspace (sends Ctrl+U)
  {
    key = 'Backspace',
    mods = 'SUPER',
    action = act.SendKey { key = 'u', mods = 'CTRL' },
  },
  -- Close current split pane
  {
    key = 'w',
    mods = 'SUPER',
    action = wezterm.action.CloseCurrentPane { confirm = true },
  },
  -- This will create a new vertical split and run your default program inside it
  {
    key = '-',
    mods = 'LEADER',
    action = wezterm.action.SplitVertical { domain = 'CurrentPaneDomain' },
  },
  -- This will create a new horizontal split and run your default program inside it
  {
    key = '|',
    mods = 'LEADER',
    action = wezterm.action.SplitHorizontal { domain = 'CurrentPaneDomain' },
  },
}

return config
