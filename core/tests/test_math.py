import math

import numpy as np
import pytest

from vtrack.mathx import (
    q_angle,
    q_clamp_angle,
    q_from_axis_angle,
    q_from_basis,
    q_from_euler,
    q_from_matrix,
    q_from_two_vectors,
    q_inv,
    q_mul,
    q_rotate,
    q_slerp,
    q_to_euler,
    q_to_matrix,
)

X, Y, Z = np.eye(3)


def close(a, b, tol=1e-6):
    return np.allclose(a, b, atol=tol)


def same_rot(a, b, tol=1e-6):
    return abs(abs(float(np.dot(a, b))) - 1.0) < tol


@pytest.mark.parametrize("a,b", [(X, Y), (X, -X), (Y, Z), (np.array([1, 2, 3.0]), np.array([-2, 0.5, 1.0]))])
def test_two_vectors(a, b):
    q = q_from_two_vectors(a, b)
    assert close(q_rotate(q, a / np.linalg.norm(a)), b / np.linalg.norm(b))


def test_matrix_roundtrip():
    q = q_from_axis_angle(np.array([1, 1, 0.3]), 1.1)
    assert same_rot(q_from_matrix(q_to_matrix(q)), q)


def test_basis():
    q = q_from_basis(Y, -X)  # +X -> +Y, +Y -> -X : 90 deg about Z
    assert same_rot(q, q_from_axis_angle(Z, math.pi / 2))


def test_euler_roundtrip():
    pitch, yaw, roll = 0.3, -0.6, 0.2
    q = q_from_euler(pitch, yaw, roll)
    assert np.allclose(q_to_euler(q), (pitch, yaw, roll), atol=1e-6)


def test_yaw_positive_turns_forward_to_left():
    # Avatar faces +Z; its left is +X. Positive yaw must look to the left.
    q = q_from_euler(0, math.radians(30), 0)
    assert q_rotate(q, Z)[0] > 0


def test_slerp_and_clamp():
    q = q_from_axis_angle(Y, 1.0)
    assert math.isclose(q_angle(q_slerp(np.array([0, 0, 0, 1.0]), q, 0.5)), 0.5, abs_tol=1e-6)
    c = q_clamp_angle(q, 0.4)
    assert math.isclose(q_angle(c), 0.4, abs_tol=1e-6)


def test_inverse():
    q = q_from_axis_angle(np.array([0.2, 1, 0.5]), 2.0)
    assert same_rot(q_mul(q, q_inv(q)), np.array([0, 0, 0, 1.0]))
