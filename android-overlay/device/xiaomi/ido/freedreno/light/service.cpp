// SPDX-License-Identifier: Apache-2.0
#define LOG_TAG "ido-light"

#include "Backlight.h"

#include <android/hardware/light/2.0/ILight.h>
#include <hidl/HidlTransportSupport.h>
#include <log/log.h>
#include <utils/Errors.h>

namespace android::hardware::light::V2_0 {
class IdoLight final : public ILight {
  public:
    Return<Status> setLight(Type type, const LightState& state) override {
        if (type != Type::BACKLIGHT) return Status::LIGHT_NOT_SUPPORTED;
        if (state.brightnessMode != Brightness::USER && state.brightnessMode != Brightness::SENSOR) {
            return Status::BRIGHTNESS_NOT_SUPPORTED;
        }
        if (state.flashMode != Flash::NONE) return Status::LIGHT_NOT_SUPPORTED;

        const int error = ido::setBacklight("/sys", state.color);
        if (error) {
            ALOGE("backlight update failed (%d)", error);
            return Status::UNKNOWN;
        }
        return Status::SUCCESS;
    }

    Return<void> getSupportedTypes(getSupportedTypes_cb callback) override {
        callback(hidl_vec<Type>{Type::BACKLIGHT});
        return Void();
    }
};
}  // namespace android::hardware::light::V2_0

int main() {
    using android::hardware::light::V2_0::IdoLight;
    // Serialize writes. Registration is independent of panel probe order.
    android::hardware::configureRpcThreadpool(1, true);
    android::sp<IdoLight> light = new IdoLight();
    if (light->registerAsService() != android::OK) {
        ALOGE("failed to register ILight/default");
        return 1;
    }
    android::hardware::joinRpcThreadpool();
    return 1;
}
