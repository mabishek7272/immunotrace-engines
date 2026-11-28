#pragma once
#include <stdint.h>
/* policy: 0 baseline, 1 residual, 2 direct; TAC always invalid. */
static const uint8_t imt_fp32_policy[2][22] = {{0,0,0,0,0,2,0,1,1,1,1,0,1,1,0,0,1,1,0,1,1,0},{0,0,0,1,0,1,0,1,1,1,1,1,1,1,0,1,1,1,0,1,1,0}};
static const uint8_t imt_int8_policy[2][22] = {{0,0,0,0,0,2,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0},{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0}};
