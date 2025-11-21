#!/bin/bash
set -e
# WORK_DIR must be code root dir
export WORK_DIR=${WORK_DIR:=$PWD}
export ENV=${ENV:="int"}
echo "WORK_DIR: $WORK_DIR, ENV: $ENV, VERSION: $VERSION"

# step 1: init path
env_dir="${WORK_DIR}/deploy/env"
azure_dir="${WORK_DIR}/deploy/azure"

# step 2: load env
init_env() {
    . ${env_dir}/common/${DEPLOY_TARGET}.env
    if [ -f "${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env" ]; then
        . ${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env
    else
        echo "警告(warning): ${env_dir}/${DEPLOY_TARGET}/env-${ENV}.env 不存在"
    fi
}

# step 3: build image url
get_image_url() {
    IMAGE_URL="${DOCKER_REGISTRY}/${IMAGE_NAME}-$ENV:$VERSION"
    echo $IMAGE_URL
}

get_resource_group() {
    echo "$RESOURCE_GROUP-$ENV"
}

# step 4: create resource group
deploy_resource_group() {
    local RESOURCE_GROUP=$1
    echo "creating resource group $RESOURCE_GROUP in sub $SUBSCRIPTION..."
    rg_exist=$(az group list --subscription $SUBSCRIPTION --query "[?name=='$RESOURCE_GROUP'].name" -o tsv)
    if [ -z "$rg_exist" ]; then
        az group create --name $RESOURCE_GROUP \
            --location $LOCATION_ABBR --subscription $SUBSCRIPTION
    else
        echo "$RESOURCE_GROUP already created"
    fi
}

# step 5: deploy container group
deploy_container_group() {
    local image_url=$1
    local RESOURCE_GROUP=$2
    echo "creating resources - $RESOURCE_GROUP..."
    output=$(az deployment group create --subscription $SUBSCRIPTION --resource-group $RESOURCE_GROUP \
        --name "deploy-$DNS_LABEL-$ENV" --template-file "${azure_dir}/main.bicep" \
    --parameters dnsLabel=$DNS_LABEL-$ENV \
        acr_server=$DOCKER_REGISTRY \
        image_url=$image_url port=$PORT \
		resource_group=$RESOURCE_GROUP)
    echo $output
}

# step 6: notify deploy result
notify_deploy_result() {
    echo "notify deploy result..."
    lark_bot_webhook="https://open.larksuite.com/open-apis/bot/v2/hook/$LARK_WEBHOOK_TOKEN"
    message_text=""
    if [ "$ENV" = "int" ]; then
        message_text="【int环境部署完成】\\n项目名称: $APP_NAME\\n分支: $BRANCH_NAME\\n版本: $VERSION"
    elif [ "$ENV" = "prod" ]; then
        message_text="【prod环境部署完成】\\n项目名称: $APP_NAME\\n分支: $BRANCH_NAME\\n版本: $VERSION"
    fi
    message="{\"msg_type\":\"text\",\"content\":{\"text\":\"$message_text\"}}"
    curl -X POST -H "Content-Type: application/json" -d "$message" $lark_bot_webhook
}

# step 6: main
init_env
deploy_resource_group $(get_resource_group)
deploy_container_group $(get_image_url) $(get_resource_group)
notify_deploy_result