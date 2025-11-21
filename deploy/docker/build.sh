#!/bin/bash
set -e

# WORK_DIR must be code root dir
export WORK_DIR=${WORK_DIR:=$PWD}
export ENV=${ENV:="int"}
echo "building image for $ENV"
echo "WORK_DIR: $WORK_DIR, ENV: $ENV, VERSION: $VERSION"

# deploy dir
deploy_dir="${WORK_DIR}/deploy"
docker_dir="${deploy_dir}/docker"
env_dir="${deploy_dir}/env"

init_common_env() {
    . ${env_dir}/common/${DEPLOY_TARGET}.env
}

init_project_env() {
  if [ -f "${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env" ]; then
    . ${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env
  else
    echo "警告(warning): ${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env 不存在"
    exit 1
  fi
}

get_image_url() {
  if [ "$DEPLOY_TARGET" = "azure" ]; then
    if [ "$ENV" = "int" ] || [ "$ENV" = "prod" ]; then
      echo "${DOCKER_REGISTRY}/${IMAGE_NAME}-$ENV:$VERSION"
    else
      echo "无效的环境: $ENV" >&2
      exit 1
    fi
  elif [ "$DEPLOY_TARGET" = "tencent" ]; then
    if [ "$ENV" = "int" ]; then
      echo "腾讯云不支持int环境" >&2
      exit 1
    fi

    image_prefix="laplacelab-svc"
    if [ "$ENV" = "test" ]; then
      image_prefix="test-${image_prefix}"
    fi
    echo "${DOCKER_REGISTRY}/${image_prefix}/${IMAGE_NAME}:$VERSION"
  fi
}

get_build_args() {
  local build_args=""
  local env_file="${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env"
  
  if [ -f "$env_file" ]; then
    # 使用 grep 过滤掉注释和空行,使用 sed 处理每一行
    build_args=$(grep -v '^#\|^$' "$env_file" | sed -E 's/^export //; s/"//g; s/(.*)=(.*)/--build-arg \1=\2/g' | tr '\n' ' ')
  fi

  echo "$build_args"
}

docker_login() {
  echo "docker login..."
  if [ "$DEPLOY_TARGET" = "azure" ]; then
    export ACR_USER="00000000-0000-0000-0000-000000000000"
    export ACR_KEY=$(az acr login -n ${DOCKER_REGISTRY} --expose-token -o tsv --query "accessToken")
    docker login ${DOCKER_REGISTRY} -u ${ACR_USER} -p ${ACR_KEY}
  else
    docker login ${DOCKER_REGISTRY} -u ${ACR_DOCKER_USERNAME} -p ${ACR_DOCKER_PASSWORD}
  fi
}

# step 1: init common env
init_common_env
# step 2: init project env
init_project_env
# step 3: get `dockerfile` path
dockerfile="${docker_dir}/Dockerfile"
# step 4: build image
echo "build image..."
# step 4.1: get image url
IMAGE_URL=$(get_image_url)
echo "IMAGE_URL: $IMAGE_URL"
# step 4.2: get build args
build_args=$(get_build_args)
echo "build_args: $build_args"
# step 4.3: build image
docker build \
  --build-arg ENV_ARG=${ENV} \
  $build_args \
  -t ${IMAGE_URL} -f ${dockerfile} ${WORK_DIR}
# step 4.4: 输出 Docker 镜像大小
echo "镜像大小:"
docker images ${IMAGE_URL} --format "{{.Size}}"

# step 5: docker login
docker_login
# step 6: push image
echo "push image..."
docker push ${IMAGE_URL}
