FROM public.ecr.aws/lambda/python:3.12

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    NOVA_ACT_SKIP_PLAYWRIGHT_INSTALL=1 \
    NOVA_ACT_HEADLESS=1 \
    NOVA_ACT_CHROME_CHANNEL=chromium \
    NOVA_ACT_BROWSER_ARGS="--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage --disable-gpu" \
    BRANDPILOT_BUILD_STAMP=2026-03-15-reportfix-v2

COPY runner/requirements.txt /var/task/runner-requirements.txt
RUN dnf install -y \
    alsa-lib \
    atk \
    at-spi2-atk \
    cups-libs \
    gtk3 \
    libXcomposite \
    libXdamage \
    libXext \
    libXfixes \
    libXrandr \
    libXScrnSaver \
    libXtst \
    libdrm \
    libxcb \
    libxkbcommon \
    nspr \
    nss \
    pango \
    xorg-x11-fonts-Type1 \
    xorg-x11-fonts-misc \
    xorg-x11-utils \
    && dnf clean all
RUN pip install --no-cache-dir -r /var/task/runner-requirements.txt
RUN python -m playwright install chromium && chmod -R 755 /ms-playwright

COPY app /var/task/app

CMD ["app.lambda_handler.handler"]
