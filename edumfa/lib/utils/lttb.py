# SPDX-FileCopyrightText: 2013 Sveinn Steinarsson <sveinn@base.is>
# SPDX-License-Identifier: MIT
# pyright: strict
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""
Largest-Triangle-Three-Buckets (LTTB) downsampling.

Port of largestTriangleThreeBuckets from Sveinn Steinarsson's MIT-licensed
reference implementation at the pinned revision below:
https://github.com/sveinn-steinarsson/flot-downsample/blob/af872e0cbc0d45ee5f12f2be3faaf31ff1067667/jquery.flot.downsample.js

The adaptation adds typed inputs, an optional x-coordinate converter, and exact
integer bucket boundaries. Thresholds below three are rejected.

Algorithm reference: Steinarsson, S. (2013), "Downsampling Time Series for
Visual Representation".
"""

from collections.abc import Callable, Sequence
from typing import SupportsFloat, TypeVar, cast

X = TypeVar("X")
Y = TypeVar("Y", bound=SupportsFloat)
MIN_SAMPLE_POINTS = 3  # Two endpoints and at least one interior point.


def lttb(
    points: Sequence[tuple[X, Y]],
    threshold: int,
    x_key: Callable[[X], SupportsFloat] | None = None,
) -> list[tuple[X, Y]]:
    """
    Downsample ``points`` to ``threshold`` points while preserving the visual shape.

    :param points: sequence of (x, y) tuples, sorted ascending by x
    :param threshold: target number of points (>= 3); if len(points) <= threshold
        the input is returned unchanged
    :param x_key: optional callable mapping x to a float (e.g. datetime.timestamp)
    :return: list of (x, y) tuples taken from ``points`` (original objects)
    """
    if threshold < MIN_SAMPLE_POINTS:
        raise ValueError("threshold must be at least 3")

    point_count = len(points)
    if threshold >= point_count:
        return list(points)

    if x_key is None:
        xs = [float(cast(SupportsFloat, point[0])) for point in points]
    else:
        xs = [float(x_key(point[0])) for point in points]
    ys = [float(p[1]) for p in points]

    interior_points = point_count - 2
    bucket_count = threshold - 2
    previous_index = 0
    sampled = [points[previous_index]]

    for bucket_index in range(bucket_count):
        # Integer division implements floor(i * every) without rounding gaps.
        average_start = (bucket_index + 1) * interior_points // bucket_count + 1
        average_end = min(
            (bucket_index + 2) * interior_points // bucket_count + 1, point_count
        )
        average_x = 0.0
        average_y = 0.0
        for index in range(average_start, average_end):
            average_x += xs[index]
            average_y += ys[index]
        average_count = average_end - average_start
        average_x /= average_count
        average_y /= average_count

        range_start = bucket_index * interior_points // bucket_count + 1
        range_end = average_start
        previous_x, previous_y = xs[previous_index], ys[previous_index]
        max_area = -1.0
        selected_index = range_start
        for index in range(range_start, range_end):
            area = (
                abs(
                    (previous_x - average_x) * (ys[index] - previous_y)
                    - (previous_x - xs[index]) * (average_y - previous_y)
                )
                * 0.5
            )
            if area > max_area:
                max_area = area
                selected_index = index

        sampled.append(points[selected_index])
        previous_index = selected_index

    sampled.append(points[-1])
    return sampled
