FROM rocker/r-ver:4.4.2

LABEL org.opencontainers.image.title="SpatialExplorer Core5 R"
LABEL org.opencontainers.image.description="R/Bioconductor environment scaffold for Core5 tools."

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    libcurl4-openssl-dev \
    libssl-dev \
    libxml2-dev \
    libhdf5-dev \
    libpng-dev \
    libjpeg-dev \
    libfreetype6-dev \
    libmagick++-dev \
    libudunits2-dev \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    && rm -rf /var/lib/apt/lists/*

COPY install_core5_r_modern.R /opt/install_core5_r_modern.R

RUN Rscript /opt/install_core5_r_modern.R

WORKDIR /workspace

CMD ["R", "--version"]
