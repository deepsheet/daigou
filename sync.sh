#!/usr/bin/env bash
# ============================================================
# SnapGlobal 一键同步：提交改动 → 拉取远端 → 推送
#
#   ./sync.sh                 提交我的全部改动 → 吸收远端新提交 → 推回去
#   ./sync.sh -m "fix: 修标题"  自定义提交信息
#   ./sync.sh --dry-run       只体检：会改什么、和远差分叉多远，不动任何东西
#   ./sync.sh --no-push       只下载（拉远端），先不上传
#   ./sync.sh --no-commit     半成品别动，只同步已提交的内容
#   ./sync.sh -- src/a.py     只提交指定文件
#
# 为什么不直接用 git pull / git push：
#   git pull 遇到本地未提交改动会直接「正在终止」并甩你一堆手工步骤；
#   本脚本先把改动提交干净再同步，真冲突时自动回退（rebase --abort），
#   保证提交和改动都不丢，最后只告诉你「下一步该做什么」。
#   全程不使用强制推送，不会覆盖同事的提交。
#
# 退出码: 0 成功 / 1 环境或参数错误 / 2 有冲突需人工处理（脚本已给出指令）
# ============================================================

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT" || exit 1

MSG=""
DRY_RUN=0
DO_PUSH=1
DO_COMMIT=1
PATHS=()

while [ $# -gt 0 ]; do
    case "$1" in
        -m)
            MSG="${2:-}"
            shift 2
            ;;
        -m*)
            MSG="${1#-m}"
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --no-push)
            DO_PUSH=0
            shift
            ;;
        --no-commit)
            DO_COMMIT=0
            shift
            ;;
        --)
            shift
            while [ $# -gt 0 ]; do
                PATHS+=("$1")
                shift
            done
            ;;
        -h|--help)
            sed -n '2,19p' "$0"
            exit 0
            ;;
        *)
            printf '\033[31m❌ 未知参数: %s（--help 查看用法）\033[0m\n' "$1" >&2
            exit 1
            ;;
    esac
done

# ---------- 环境检查 ----------
if ! git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    printf '\033[31m❌ 当前目录还不是 git 仓库：%s\033[0m\n' "$ROOT"
    echo "   先初始化并绑定远端，例如："
    echo "     git init && git add -A && git commit -m 'init: SnapGlobal 骨架'"
    echo "     git remote add origin <仓库地址>"
    echo "     git push -u origin main"
    exit 1
fi

BRANCH="$(git symbolic-ref --short HEAD 2>/dev/null)" || {
    printf '\033[31m❌ 当前处于 detached HEAD，请先切回分支再同步\033[0m\n'
    exit 1
}

UPSTREAM="$(git rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null)"
if [ -z "$UPSTREAM" ]; then
    printf '\033[31m❌ 分支 %s 还没有上游（upstream）\033[0m\n' "$BRANCH"
    echo "   首次推送：git push -u origin $BRANCH"
    exit 1
fi

# ---------- 只体检 ----------
if [ "$DRY_RUN" = "1" ]; then
    echo "🔎 体检模式（不会改动任何东西）"
    echo ""
    echo "--- 工作区状态 ---"
    git status --short
    echo ""
    echo "--- 与远端比对本 ---"
    git fetch --quiet origin || { echo "（fetch 失败，分叉数基于旧数据）"; }
    git rev-list --left-right --count "HEAD...$UPSTREAM" \
        | awk '{printf "本地领先 %s 个提交，远端领先 %s 个提交\n", $1, $2}'
    exit 0
fi

# ---------- 1. 提交本地改动 ----------
if [ "$DO_COMMIT" = "1" ]; then
    if [ ${#PATHS[@]} -gt 0 ]; then
        git add -- "${PATHS[@]}"
    else
        git add -A
    fi

    if git diff --cached --quiet; then
        echo "ℹ️  没有待提交的改动"
    else
        [ -n "$MSG" ] || MSG="chore: 同步 $(date '+%Y-%m-%d %H:%M')"
        git commit -m "$MSG" || exit 1
        printf '\033[32m✓ 已提交：%s\033[0m\n' "$MSG"
    fi
else
    echo "⏭️  跳过提交（--no-commit），未提交的改动保持原样"
fi

# ---------- 2. 拉取远端 ----------
echo ""
echo "⬇️  拉取远端 $UPSTREAM ..."
if ! git fetch origin; then
    printf '\033[31m❌ 拉取失败（网络或权限问题），本地提交未动\033[0m\n'
    exit 1
fi

if git rebase "$UPSTREAM"; then
    printf '\033[32m✓ 已与远端对齐\033[0m\n'
else
    git rebase --abort > /dev/null 2>&1 || true
    printf '\033[31m❌ 与 %s 有冲突，已自动回退（rebase --abort），提交和改动都还在\033[0m\n' "$UPSTREAM"
    echo "   下一步手动处理："
    echo "     git fetch origin"
    echo "     git rebase $UPSTREAM     # 冲突处改完：git add <file> && git rebase --continue"
    echo "     ./sync.sh"
    exit 2
fi

# ---------- 3. 推送 ----------
if [ "$DO_PUSH" = "1" ]; then
    AHEAD="$(git rev-list --count "$UPSTREAM..HEAD")"
    if [ "$AHEAD" = "0" ]; then
        echo "ℹ️  没有需要推送的提交"
    else
        echo ""
        echo "⬆️  推送 $AHEAD 个提交到 $UPSTREAM ..."
        if git push origin "$BRANCH"; then
            printf '\033[32m✅ 同步完成：%s → %s\033[0m\n' "$BRANCH" "$UPSTREAM"
        else
            printf '\033[31m❌ 推送被拒绝（可能有人刚推了新提交），重跑 ./sync.sh 会先拉取再推\033[0m\n'
            exit 2
        fi
    fi
else
    echo "⏭️  跳过推送（--no-push），远端未改动"
fi
