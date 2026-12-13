# Direnv
if $(command -v direnv 1>/dev/null); then
    eval "$(direnv hook zsh)"
fi

# Zoxide
if $(command -v zoxide 1>/dev/null); then
    eval "$(zoxide init zsh --cmd cd)"
fi

# Ruby
if $(command -v ruby 1>/dev/null); then
    # `gem env user_gemhome` needs RubyGems >= 3.2; macOS ships an older one.
    export GEM_HOME="$(ruby -e 'print Gem.user_dir')"
    export PATH="$PATH:$GEM_HOME/bin"
fi

# Set up fzf key bindings and fuzzy completion
if $(command -v fzf 1>/dev/null); then
    source <(fzf --zsh)
fi
