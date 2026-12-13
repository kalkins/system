# Let the terminal and the multiplexer advertise their own capabilities.
# Hardcoding TERM here applied to every interactive shell, including ones
# inside tmux, which misreported what the terminal could do and stopped tmux
# negotiating the extended key protocol. ghostty sets xterm-ghostty and tmux
# sets tmux-256color; only fill in a value if nothing did.
if [ -z "$TERM" ] || [ "$TERM" = dumb ]; then
    export TERM=xterm-256color
fi

# Over SSH the client's TERM is passed through, but this host may have no
# terminfo entry for it (xterm-ghostty on a Mac, whose entry lives inside
# Ghostty.app and is only wired up for Ghostty's own local sessions). Without
# one, zsh has no colours and mis-handles backspace and the arrow keys.
#
# Ask zsh's own terminfo rather than infocmp: they can link different
# ncurses builds. macOS's /bin/zsh uses the system ncurses 5.4, which cannot
# read Ghostty's entry at all, while Homebrew's zsh and infocmp can.
zmodload zsh/terminfo
if [[ -z ${terminfo[colors]} ]]; then
    ghostty_terminfo=/Applications/Ghostty.app/Contents/Resources/terminfo
    if [[ $TERM == xterm-ghostty && -d $ghostty_terminfo ]]; then
        # Assigning TERMINFO or TERM makes zsh reload its terminfo; silence
        # the "can't find terminal definition" this prints if it still fails.
        { export TERMINFO=$ghostty_terminfo; export TERM=$TERM; } 2>/dev/null
    fi
    if [[ -z ${terminfo[colors]} ]]; then
        { export TERM=xterm-256color; unset TERMINFO; } 2>/dev/null
    fi
    unset ghostty_terminfo
fi

export EDITOR=vim
export PAGER=less

# History
HISTSIZE=10000
SAVEHIST=$HISTSIZE
HISTFILE=~/.zsh_history

# Append each command to the history file as soon as it finishes, rather than
# only when the shell exits. Without this, killing sway takes the terminals
# with it before zsh ever writes, losing the whole session's history.
#
# SHARE_HISTORY would also do this, but it additionally imports other shells'
# commands live -- with one terminal per role across several project
# workspaces that would mix unrelated projects into the up-arrow search bound
# in 40-keybinds.zsh.
setopt INC_APPEND_HISTORY_TIME
setopt EXTENDED_HISTORY
setopt HIST_IGNORE_DUPS
setopt HIST_IGNORE_SPACE
setopt HIST_REDUCE_BLANKS
