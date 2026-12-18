// SPDX-License-Identifier: MIT
/* Exercise pinned minigbm's actual layout calculation without opening a device. */
#include "msm.c"

int main(void)
{
	struct bo bo = { 0 };
	bo.meta.width = 720;
	bo.meta.height = 1280;
	bo.meta.format = DRM_FORMAT_ABGR8888;
	bo.meta.num_planes = 1;
	msm_calculate_layout(&bo);
	assert(bo.meta.strides[0] == 768 * 4);
	assert(bo.meta.total_size == 768 * 4 * 1280);
	bo.meta.format = DRM_FORMAT_NV12;
	bo.meta.num_planes = 2;
	msm_calculate_layout(&bo);
	assert(bo.meta.strides[0] == 768 && bo.meta.strides[1] == 768);
	assert(bo.meta.offsets[1] == 768 * 1280);
	assert(bo.meta.total_size == 768 * 1920 + 12288);
	assert(msm_resolve_format(NULL, DRM_FORMAT_FLEX_IMPLEMENTATION_DEFINED,
				  BO_USE_CAMERA_WRITE) == DRM_FORMAT_NV12);
	assert(msm_resolve_format(NULL, DRM_FORMAT_FLEX_IMPLEMENTATION_DEFINED,
				  BO_USE_RENDERING) == DRM_FORMAT_XBGR8888);
	const uint64_t ubwc = DRM_FORMAT_MOD_QCOM_COMPRESSED;

	assert(msm_bo_create_with_modifiers(&bo, 720, 1280, DRM_FORMAT_NV12,
					    &ubwc, 1) == -EINVAL);
	return 0;
}
