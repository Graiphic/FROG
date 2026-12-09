// SPDX-License-Identifier: Apache-2.0
#pragma once

namespace frog::semantics::onnx_arity {
// Fixed ports such as the Einsum equation and Split axis are separate.
inline constexpr unsigned maximumTensorArity = 64;
}
