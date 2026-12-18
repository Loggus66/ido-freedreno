// SPDX-License-Identifier: GPL-2.0-only
/* Xiaomi Redmi 3. No panel detection or bootloader state assumptions. */
#include <linux/backlight.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of_device.h>
#include <linux/regulator/consumer.h>

#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>
#include <video/mipi_display.h>

struct ido_cmd {
	u8 type, delay_ms, len;
	u8 data[27];
};

struct ido_desc {
	const struct ido_cmd *on, *off;
	unsigned int num_on, num_off;
	bool off_lp, dcs_backlight;
	u8 lanes, init_ms;
	unsigned long flags;
	u8 reset[10], num_reset;
	struct drm_display_mode mode;
};

#include "panel-xiaomi-ido-data.h"

MODULE_DEVICE_TABLE(of, ido_of_match);

struct ido_panel {
	struct drm_panel panel;
	const struct ido_desc *desc;
	struct mipi_dsi_device *dsi;
	struct gpio_desc *reset;
	struct regulator_bulk_data supplies[4];
	struct backlight_device *dcs_bl;
	struct mutex lock; /* Serializes DCS brightness with power transitions. */
	bool prepared;
};

static inline struct ido_panel *to_ido(struct drm_panel *panel)
{
	return container_of(panel, struct ido_panel, panel);
}

/* Keep long writes even for two-byte payloads (including generic 0x29). */
static int ido_send(struct ido_panel *ctx, const struct ido_cmd *cmd,
		    unsigned int count, bool lp)
{
	struct mipi_dsi_device *dsi = ctx->dsi;
	struct mipi_dsi_msg msg = {
		.channel = dsi->channel,
		.flags = lp ? MIPI_DSI_MSG_USE_LPM : 0,
	};
	unsigned int i;
	ssize_t ret;

	for (i = 0; i < count; i++) {
		msg.type = cmd[i].type;
		msg.tx_buf = cmd[i].data;
		msg.tx_len = cmd[i].len;
		ret = dsi->host->ops->transfer(dsi->host, &msg);
		if (ret < 0 || ret < msg.tx_len) {
			dev_err(&dsi->dev, "packet %u (0x%02x) failed: %zd\n",
				i, msg.type, ret);
			return ret < 0 ? ret : -EIO;
		}
		if (cmd[i].delay_ms)
			msleep(cmd[i].delay_ms);
	}
	return 0;
}

static void ido_power_off(struct ido_panel *ctx, int enabled)
{
	gpiod_set_value_cansleep(ctx->reset, 1);
	while (enabled) {
		struct regulator_bulk_data *s = &ctx->supplies[--enabled];

		if (regulator_disable(s->consumer))
			dev_warn(&ctx->dsi->dev, "failed to disable %s\n", s->supply);
		if (enabled == 3)
			usleep_range(3000, 3500);
	}
}

static int ido_prepare_locked(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);
	const struct ido_desc *d = ctx->desc;
	unsigned int i;
	int ret;

	if (ctx->prepared)
		return 0;

	/* The TPS65132 outputs must not come up in parallel. */
	for (i = 0; i < ARRAY_SIZE(ctx->supplies); i++) {
		ret = regulator_enable(ctx->supplies[i].consumer);
		if (ret) {
			ido_power_off(ctx, i);
			return ret;
		}
	}

	for (i = 0; i < d->num_reset; i += 2) {
		/* The original table describes electrical levels, reset is active low. */
		gpiod_set_value_cansleep(ctx->reset, !d->reset[i]);
		msleep(d->reset[i + 1]);
	}
	if (d->init_ms)
		msleep(d->init_ms);

	ret = ido_send(ctx, d->on, d->num_on, true);
	if (ret) {
		ido_power_off(ctx, ARRAY_SIZE(ctx->supplies));
		return ret;
	}
	ctx->prepared = true;
	return 0;
}

static int ido_unprepare_locked(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);
	const struct ido_desc *d = ctx->desc;
	int ret;

	if (!ctx->prepared)
		return 0;

	ctx->prepared = false;
	ret = ido_send(ctx, d->off, d->num_off, d->off_lp);
	ido_power_off(ctx, ARRAY_SIZE(ctx->supplies));
	return ret;
}

static int ido_prepare(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);
	int ret;

	mutex_lock(&ctx->lock);
	ret = ido_prepare_locked(panel);
	mutex_unlock(&ctx->lock);
	return ret;
}

static int ido_unprepare(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);
	int ret;

	mutex_lock(&ctx->lock);
	ret = ido_unprepare_locked(panel);
	mutex_unlock(&ctx->lock);
	return ret;
}

static int ido_bl_update(struct backlight_device *bl)
{
	struct ido_panel *ctx = bl_get_data(bl);
	struct ido_cmd cmd = {
		.type = MIPI_DSI_DCS_SHORT_WRITE_PARAM,
		.len = 2,
		.data = { MIPI_DCS_SET_DISPLAY_BRIGHTNESS, backlight_get_brightness(bl) },
	};
	int ret;

	mutex_lock(&ctx->lock);
	ret = ctx->prepared ? ido_send(ctx, &cmd, 1, true) : 0;
	mutex_unlock(&ctx->lock);
	return ret;
}

static const struct backlight_ops ido_bl_ops = {
	.update_status = ido_bl_update,
};

static int ido_enable(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);

	if (!ctx->prepared)
		return -EIO;

	return ctx->dcs_bl ? backlight_enable(ctx->dcs_bl) : 0;
}

static int ido_disable(struct drm_panel *panel)
{
	struct ido_panel *ctx = to_ido(panel);

	return ctx->dcs_bl ? backlight_disable(ctx->dcs_bl) : 0;
}

static int ido_get_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	struct drm_display_mode *mode;

	mode = drm_mode_duplicate(connector->dev, &to_ido(panel)->desc->mode);
	if (!mode)
		return -ENOMEM;

	drm_mode_set_name(mode);
	mode->type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED;
	connector->display_info.width_mm = mode->width_mm;
	connector->display_info.height_mm = mode->height_mm;
	drm_mode_probed_add(connector, mode);
	return 1;
}

static const struct drm_panel_funcs ido_funcs = {
	.prepare = ido_prepare,
	.unprepare = ido_unprepare,
	.enable = ido_enable,
	.disable = ido_disable,
	.get_modes = ido_get_modes,
};

static int ido_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev = &dsi->dev;
	const struct backlight_properties props = {
		.type = BACKLIGHT_RAW,
		.max_brightness = 255,
		.brightness = 96,
		.power = FB_BLANK_POWERDOWN,
	};
	struct ido_panel *ctx;
	int ret;

	ctx = devm_kzalloc(dev, sizeof(*ctx), GFP_KERNEL);
	if (!ctx)
		return -ENOMEM;
	ctx->desc = of_device_get_match_data(dev);
	if (!ctx->desc)
		return -ENODEV;

	mutex_init(&ctx->lock);
	ctx->dsi = dsi;
	mipi_dsi_set_drvdata(dsi, ctx);
	dsi->lanes = ctx->desc->lanes;
	dsi->format = MIPI_DSI_FMT_RGB888;
	dsi->mode_flags = ctx->desc->flags;
	ctx->supplies[0].supply = "vdd";
	ctx->supplies[1].supply = "vddio";
	ctx->supplies[2].supply = "vsp";
	ctx->supplies[3].supply = "vsn";
	ret = devm_regulator_bulk_get(dev, ARRAY_SIZE(ctx->supplies), ctx->supplies);
	if (ret)
		return dev_err_probe(dev, ret, "panel supplies\n");

	ctx->reset = devm_gpiod_get(dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(ctx->reset))
		return dev_err_probe(dev, PTR_ERR(ctx->reset), "panel reset\n");

	drm_panel_init(&ctx->panel, dev, &ido_funcs, DRM_MODE_CONNECTOR_DSI);
	if (ctx->desc->dcs_backlight) {
		ctx->dcs_bl = devm_backlight_device_register(dev, dev_name(dev), dev,
							     ctx, &ido_bl_ops, &props);
		if (IS_ERR(ctx->dcs_bl))
			return PTR_ERR(ctx->dcs_bl);
	} else {
		ret = drm_panel_of_backlight(&ctx->panel);
		if (ret)
			return ret;
	}
	drm_panel_add(&ctx->panel);
	ret = mipi_dsi_attach(dsi);
	if (ret)
		drm_panel_remove(&ctx->panel);
	return ret;
}

static void ido_shutdown(struct mipi_dsi_device *dsi)
{
	struct ido_panel *ctx = mipi_dsi_get_drvdata(dsi);

	drm_panel_disable(&ctx->panel);
	drm_panel_unprepare(&ctx->panel);
}

static void ido_remove(struct mipi_dsi_device *dsi)
{
	struct ido_panel *ctx = mipi_dsi_get_drvdata(dsi);

	ido_shutdown(dsi);
	mipi_dsi_detach(dsi);
	drm_panel_remove(&ctx->panel);
}

static struct mipi_dsi_driver ido_driver = {
	.probe = ido_probe,
	.remove = ido_remove,
	.shutdown = ido_shutdown,
	.driver = {
		.name = "panel-xiaomi-ido",
		.of_match_table = ido_of_match,
	},
};
module_mipi_dsi_driver(ido_driver);

MODULE_DESCRIPTION("Xiaomi Redmi 3 DSI panels");
MODULE_LICENSE("GPL");
