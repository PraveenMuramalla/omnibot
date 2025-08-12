IMAGE_NAME=ghcr.io/lbnl-science-it/omnibot

latest:
	docker build -t $(IMAGE_NAME):latest . \
	&& docker push $(IMAGE_NAME):latest 

dev:
	TAG=dev
	docker build -t $(IMAGE_NAME):dev . \
	&& docker push $(IMAGE_NAME):dev 
