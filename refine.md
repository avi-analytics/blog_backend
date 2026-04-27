# Creation of Dashboard
- This project is creating a dashboard showing granular heatmap.

# Frontend
- In the front end, add following
- User should be able to zoom in, zoom out, select a point and fetch heatmap for the selected point. User should be able to reset heatmap and selected point too. User should be able to filter zones with high, low medium temprature (using a slider; slider should have allow to select a range to be displayed).
# Middleware server
- Server should be able to call google earth engine.
- It should be deployable on reactor or similar platform in addition to running locally. 
- It should be pingable; so that it can be kept awake on free tier. 

# Pinger
- There should be cronjob capable of running locally and as github actions. It should ping middleware at a specific interval (10 minutes) to keep middleware alive.