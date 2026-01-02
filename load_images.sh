set -e  

clusterName="infs-3208-project"

images=(
    "infs-3208-project-postgres"
    "infs-3208-project-auth-service"
    "infs-3208-project-leaderboard-service"
    "infs-3208-project-prompt-service"
    "infs-3208-project-search-service"
    "infs-3208-project-scheduler-service"
    "infs-3208-project-vote-service"
    "infs-3208-project-broadcast-service"
    "infs-3208-project-gateway"
    "infs-3208-project-website"
)

echo "Loading Docker images into Kind cluster: $clusterName"

for image in "${images[@]}"; do
    echo "Loading image into Kind cluster: $image"
    kind load docker-image "$image" --name "$clusterName"
    echo "Done: $image"
    echo "------------------------------------------------------------"
done

echo "All images loaded successfully into Kind cluster '$clusterName'"
