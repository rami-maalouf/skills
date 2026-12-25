#!/bin/bash

# define paths
CONFIG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)" || exit 1
WORKSPACE_DIR="$(dirname "$CONFIG_DIR")"
MODE="${1:-all}"

case "$MODE" in
    all) echo "Setting up symlinks for all AI agents..." ;;
    --collections-only) echo "Setting up project skill collections..." ;;
    --hd-gif-only) echo "Setting up hd-gif..." ;;
    *)
        echo "Usage: bash setup_symlinks.sh [--collections-only | --hd-gif-only]"
        exit 2
        ;;
esac

# safely create a symlink without overwriting a real file
safe_link() {
    local source_file="$1"
    local target_link="$2"
    local backup_path

    # preserve real files and directories before linking
    if [ -e "$target_link" ] && [ ! -L "$target_link" ]; then
        backup_path="${target_link}.bak"
        if [ -e "$backup_path" ] || [ -L "$backup_path" ]; then
            backup_path="${target_link}.bak.$(date +%Y%m%d-%H%M%S)"
        fi
        echo "  [Backup] Existing file found. Backing up to $backup_path"
        mv "$target_link" "$backup_path"
    fi

    ln -sfn "$source_file" "$target_link" || return 1
    echo "  [Linked] $target_link -> $source_file"
}

# print the "../" chain that leads from a folder inside life-os back to its root
path_to_root() {
    local rel="${1#"$WORKSPACE_DIR"/}"
    local up=""
    local IFS=/
    local part
    for part in $rel; do
        up="../$up"
    done
    printf '%s' "$up"
}

# install one canonical skill into every project-level agent skill surface
link_collection_skill() {
    local skill_name="$1"
    local target_dir="$2"
    local source_dir="$CONFIG_DIR/skills/$skill_name"

    if [ ! -f "$source_dir/SKILL.md" ]; then
        echo "  [Error] Missing canonical skill: $source_dir/SKILL.md"
        return 1
    fi

    # relative, so the link works wherever life-os is cloned
    safe_link "$(path_to_root "$target_dir/.agents/skills")ai-agents-config/skills/$skill_name" \
        "$target_dir/.agents/skills/$skill_name"
    safe_link "../../.agents/skills/$skill_name" "$target_dir/.agent/skills/$skill_name"
    safe_link "../../.agents/skills/$skill_name" "$target_dir/.claude/skills/$skill_name"
}

# materialize each tracked skill collection as a workspace directory
link_skill_collections() {
    local collection_dir
    local collection_name
    local collection_path
    local target_dir
    local skill_name

    for collection_dir in "$CONFIG_DIR/skill-collections"/*; do
        [ -d "$collection_dir" ] || continue

        collection_name="$(basename "$collection_dir")"
        target_dir="$WORKSPACE_DIR/$collection_name"

        # an optional "path" file places the workspace below the root (e.g. creative-arts/storytelling)
        if [ -f "$collection_dir/path" ]; then
            read -r collection_path < "$collection_dir/path"
            target_dir="$WORKSPACE_DIR/$collection_path"
        fi

        echo "Linking skill collection: $collection_name..."
        mkdir -p "$target_dir/.agents/skills"
        mkdir -p "$target_dir/.agent/skills"
        mkdir -p "$target_dir/.claude/skills"

        if [ -f "$collection_dir/README.md" ]; then
            safe_link "$(path_to_root "$target_dir")ai-agents-config/skill-collections/$collection_name/README.md" \
                "$target_dir/README.md"
        fi

        if [ ! -f "$collection_dir/skills.txt" ]; then
            echo "  [Error] Missing collection manifest: $collection_dir/skills.txt"
            return 1
        fi

        while IFS= read -r skill_name || [ -n "$skill_name" ]; do
            case "$skill_name" in
                ""|\#*) continue ;;
            esac
            link_collection_skill "$skill_name" "$target_dir" || return 1
        done < "$collection_dir/skills.txt"
    done
}

link_hd_gif() {
    local skill_dir
    # avoid the shared ~/.agents/skills path, which Gemini CLI auto-discovers.
    for skill_dir in ~/.claude/skills ~/.codex/skills ~/.cursor/skills \
        ~/.gemini/config/skills ~/.config/opencode/skills; do
        mkdir -p "$skill_dir" || return 1
        safe_link "$CONFIG_DIR/skills/hd-gif" "$skill_dir/hd-gif" || return 1
    done
    mkdir -p ~/.gemini/commands || return 1
    safe_link "$CONFIG_DIR/gemini/commands/hd-gif.toml" ~/.gemini/commands/hd-gif.toml
}

if [ "$MODE" = "--hd-gif-only" ]; then
    link_hd_gif
    exit $?
fi

if [ "$MODE" = "--collections-only" ]; then
    link_skill_collections
    echo "All project skill collections have been linked!"
    exit 0
fi

# shared agent instructions from one source
echo "Linking shared AGENTS.md..."
mkdir -p ~/.claude ~/.codex ~/.gemini
safe_link "$CONFIG_DIR/AGENTS.md" ~/AGENTS.md
safe_link "$CONFIG_DIR/AGENTS.md" ~/.claude/CLAUDE.md
safe_link "$CONFIG_DIR/AGENTS.md" ~/.codex/AGENTS.md
safe_link "$CONFIG_DIR/AGENTS.md" ~/.gemini/GEMINI.md

# keep r2 credentials in each machine's private rclone config
mkdir -p "$HOME/.local/bin"
uploader="$HOME/.local/bin/r2-upload"
if [[ ! -e "$uploader" && ! -L "$uploader" ]]; then
    ln -s "$CONFIG_DIR/automation/r2-upload" "$uploader" || exit 1
elif [[ ! "$uploader" -ef "$CONFIG_DIR/automation/r2-upload" ]]; then
    echo "Existing $uploader left unchanged. Check the upload command before use." >&2
fi

# claude code
echo "Linking Claude Code..."
mkdir -p ~/.claude
safe_link "$CONFIG_DIR/claude-code/config/settings.json" ~/.claude/settings.json

# codex
echo "Linking Codex..."
mkdir -p ~/.codex/rules
safe_link "$CONFIG_DIR/codex/config.toml" ~/.codex/config.toml
safe_link "$CONFIG_DIR/codex/rules/default.rules" ~/.codex/rules/default.rules

# gemini
echo "Linking Gemini..."
mkdir -p ~/.gemini
# gemini.md is linked to the shared agents.md above
# safe_link "$CONFIG_DIR/gemini/settings.json" ~/.gemini/settings.json

# antigravity
echo "Linking Antigravity..."
mkdir -p ~/.gemini/antigravity
# safe_link "$CONFIG_DIR/gemini/commandAllowlist.txt" ~/.gemini/antigravity/commandAllowlist.txt

# global skills: canonical copy in ai-agents-config, exposed to every agent
# via ~/.agents/skills. ~/.claude/skills links straight to the canonical copy:
# the unblocked cli syncs its skills once a day and deletes every link in
# ~/.claude/skills that goes through ~/.agents/skills to a symlink there
echo "Linking global skills..."
mkdir -p ~/.agents/skills ~/.claude/skills ~/.codex/skills
for skill_name in mac-health mac-spotlight mac-reboot-check t3-fork co-ceo metacognitive-architect thought-partner read-aloud morning-brief project-wrap-up time-today elevenreader firecrawl-scrape firecrawl-docs rami-speak; do
    safe_link "$CONFIG_DIR/skills/$skill_name" ~/.agents/skills/"$skill_name"
    safe_link "$CONFIG_DIR/skills/$skill_name" ~/.claude/skills/"$skill_name"
    safe_link ~/.agents/skills/"$skill_name" ~/.codex/skills/"$skill_name"
done

# expose the footage ingest skill through the configured local harnesses
for skill_dir in ~/.agents/skills ~/.codex/skills ~/.claude/skills ~/.cursor/skills \
    ~/.gemini/skills ~/.gemini/antigravity/skills ~/.config/opencode/skills; do
    mkdir -p "$skill_dir"
    safe_link "$CONFIG_DIR/skills/raw-footage-ingest" "$skill_dir/raw-footage-ingest"
done

link_hd_gif || exit 1

link_skill_collections

echo "All symlinks have been safely created!"
