#!/bin/bash

echo "current env: $ENV"

# 初始化标签
tag="$(date +%Y%m%d%H%M)"
if [ "$ENV" == "prod" ]; then
    # 生产环境版本号: 当前主版本号`3` + 次版本号`2` + 修复版本号`0`
    tag="v1.0.0"
fi

init_git_committer() {
    # 配置 Git 提交者信息
    git config --global user.name "GitHub Actions"
    git config --global user.email "actions@github.com"
}

# 检查当前 commit 是否已有标签
# 如果有标签，则直接将其作为 VERSION 环境变量传递, 并返回
check_current_commit_tag() {
    # Delete all local tags
    git tag -l | xargs git tag -d
    # fetch all remote tags
    git fetch --tags
    # 获取当前分支的最新 commit
    latest_commit=$(git rev-parse HEAD)

    # 检查该 commit 是否已有标签
    if [ "$ENV" == "prod" ]; then
        # 获取最新的正式标签
        existing_tag=$(git tag --points-at $latest_commit | grep -v "\-test$")
    fi

    if [ -n "$existing_tag" ]; then
        echo "当前 commit 已经有标签: ${existing_tag}，跳过推送标签。"
        # 如果已有标签，直接将其作为 VERSION 环境变量传递
        tag=$existing_tag
        echo "VERSION=$tag" >> $GITHUB_ENV
        return 0
    else
        return 1
    fi
}

# 尝试获取最新标签
get_latest_tag() {
    if [ "$ENV" == "prod" ]; then
        echo "当前为正式环境"
        tag=$(git describe --tags --abbrev=0 --match "v[0-9]*.[0-9]*.[0-9]*" --exclude "*-*" 2>/dev/null) || {
            echo "当前仓库没有任何标签，将使用初始版本号 v1.0.0" 
            tag="v1.0.0"
        }
    fi
}

change_tag_version() {
    if [ "$ENV" == "prod" ]; then
        # 提取主版本号、次版本号和修复号
        # 假设版本号是按照 'vX.Y.Z' 的格式
        major_version=$(echo $tag | grep -oE '^v[0-9]+' | grep -oE '[0-9]+')
        minor_version=$(echo $tag | grep -oE '\.[0-9]+\.' | grep -oE '[0-9]+')
        patch_version=$(echo $tag | grep -oE '\.[0-9]+(-test)?$' | grep -oE '[0-9]+')

        # 检查是否有 breaking change、功能增加或修复的提交
        # 假设使用 commit 信息中的关键词来决定版本更新类型

        # 查找最近的 commit 中是否包含 "breaking change" 或 "feat"、"fix"
        breaking_change=$(git log -1 --pretty=%B | grep -i "breaking change")
        new_feature=$(git log -1 --pretty=%B | grep -i "feat")
        bug_fix=$(git log -1 --pretty=%B | grep -iE "fix|perf|style|hotfix")
        # 如果包含 "refactor"、"chore"、"doc"、"build"、"ci"、"test"、"revert"，则版本号无变化
        no_version_change=$(git log -1 --pretty=%B | grep -iE "refactor|chore|doc|build|ci|test|revert")

        # 增加版本号的规则
        if [ -n "$breaking_change" ]; then
            # 如果包含 "breaking change"，增加主版本号
            major_version=$((major_version + 1))
            minor_version=0  # 重置次版本号
            patch_version=0  # 重置修复版本号
            echo "检测到 breaking change, 更新主版本号，版本为: v$major_version.$minor_version.$patch_version"
        elif [ -n "$new_feature" ]; then
            # 如果包含 "feat"，增加次版本号
            minor_version=$((minor_version + 1))
            patch_version=0  # 重置修复版本号
            echo "检测到新功能发布, 更新次版本号，版本为: v$major_version.$minor_version.$patch_version"
        elif [ -n "$bug_fix" ]; then
            # 如果包含 "fix"，增加修复版本号
            patch_version=$((patch_version + 1))
            echo "检测到补丁修复, 更新修复版本号，版本为: v$major_version.$minor_version.$patch_version"
        elif [ -n "$no_version_change" ]; then
            echo "版本号无变化, 当前版本号: v$major_version.$minor_version.$patch_version"
        else
            echo "commit信息不规范，请检测commit信息"
            exit 1
        fi

        tag="v$major_version.$minor_version.$patch_version"
        echo "待更新版本号: $tag"
    else
        if [ "$ENV" == "int" ]; then
            echo "当前为开发环境，版本号无变化"
        elif [ "$ENV" == "test" ]; then
            echo "当前为测试环境，版本号无变化" 
        fi
    fi
}

create_new_tag() {
    if [ "$ENV" == "prod" ]; then   
        # 创建新的标签
        git tag -a $tag -m "$tag"
        git push origin $tag
        echo "已创建新标签: $tag"
    else
        if [ "$ENV" == "int" ]; then
            echo "当前为开发环境，版本号无变化"
        elif [ "$ENV" == "test" ]; then
            echo "当前为测试环境，版本号无变化" 
        fi
    fi
}

main() {
    # 初始化 Git 提交者信息
    init_git_committer
    # 检查当前 commit 是否已有标签
    if_has_tag=$(check_current_commit_tag)
    if [ $? -eq 0 ]; then
        echo "当前 commit 已有标签，跳过版本号更新"
        exit 0
    fi
    # 获取最新标签
    get_latest_tag
    # 修改版本号
    change_tag_version
    # 创建新标签
    create_new_tag
    echo "VERSION=$tag" >> $GITHUB_ENV
}

main
