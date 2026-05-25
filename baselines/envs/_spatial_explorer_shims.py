"""SpatialExplorer runtime shims for Linux/WSL2 stack.

Loaded automatically via _spatial_explorer_shims.pth.

Provides:
1. scipy.misc.derivative (removed in scipy 1.15+) — needed by somde / SpatialDE
2. scipy.misc.logsumexp (moved to scipy.special) — needed by SpatialDE
3. orderedset → ordered_set alias — needed by DeepTalk_ST
"""
import sys
import warnings

warnings.filterwarnings('ignore', category=DeprecationWarning, module='scipy.misc')

# Shim 1+2: scipy.misc back-compat
try:
    import scipy.misc

    if not hasattr(scipy.misc, 'derivative'):
        try:
            from scipy.differentiate import derivative as _d_impl

            def _derivative_compat(func, x0, dx=1.0, n=1, args=(), order=3):
                try:
                    res = _d_impl(lambda v: func(v, *args), x0)
                    return res.df if hasattr(res, 'df') else res
                except Exception:
                    return (func(x0 + dx, *args) - func(x0 - dx, *args)) / (2 * dx)

            scipy.misc.derivative = _derivative_compat
        except ImportError:
            def _derivative_numeric(func, x0, dx=1e-6, n=1, args=(), order=3):
                return (func(x0 + dx, *args) - func(x0 - dx, *args)) / (2 * dx)
            scipy.misc.derivative = _derivative_numeric

    if not hasattr(scipy.misc, 'logsumexp'):
        from scipy.special import logsumexp as _ls
        scipy.misc.logsumexp = _ls
except ImportError:
    pass

# Shim 3: orderedset → ordered_set
try:
    import orderedset  # noqa: F401
except ImportError:
    try:
        import ordered_set
        sys.modules['orderedset'] = ordered_set
        if hasattr(ordered_set, 'OrderedSet'):
            sys.modules['orderedset'].OrderedSet = ordered_set.OrderedSet
    except ImportError:
        pass

# Shim 4: zarr 3.x breaking changes
try:
    import zarr
    import zarr.errors
    import zarr.storage

    # 4a: MetadataError → MetadataValidationError
    if not hasattr(zarr.errors, 'MetadataError'):
        if hasattr(zarr.errors, 'MetadataValidationError'):
            zarr.errors.MetadataError = zarr.errors.MetadataValidationError
        else:
            class MetadataError(Exception):
                pass
            zarr.errors.MetadataError = MetadataError

    # 4b: FSStore → FsspecStore (zarr 3 renamed/unified)
    if not hasattr(zarr.storage, 'FSStore'):
        if hasattr(zarr.storage, 'FsspecStore'):
            zarr.storage.FSStore = zarr.storage.FsspecStore
        elif hasattr(zarr.storage, 'RemoteStore'):
            zarr.storage.FSStore = zarr.storage.RemoteStore
        else:
            zarr.storage.FSStore = zarr.storage.LocalStore

    # 4c: DirectoryStore → LocalStore
    if not hasattr(zarr.storage, 'DirectoryStore'):
        if hasattr(zarr.storage, 'LocalStore'):
            zarr.storage.DirectoryStore = zarr.storage.LocalStore
except ImportError:
    pass

# Shim 5: dask query planning — silence legacy warning & force new impl
import os
os.environ.setdefault('DASK_DATAFRAME__QUERY_PLANNING', 'True')

# Shim 6: numpy 2.0 removed np.bool8 / np.float128 etc; some older tools still use them
try:
    import numpy as _np
    if not hasattr(_np, 'bool8'):
        _np.bool8 = _np.bool_
    if not hasattr(_np, 'object0'):
        _np.object0 = _np.object_
    if not hasattr(_np, 'str0'):
        _np.str0 = _np.str_
    if not hasattr(_np, 'bytes0'):
        _np.bytes0 = _np.bytes_
    if not hasattr(_np, 'int0'):
        _np.int0 = _np.intp
    if not hasattr(_np, 'uint0'):
        _np.uint0 = _np.uintp
    if not hasattr(_np, 'void0'):
        _np.void0 = _np.void
    # Removed aliases that some packages still reference
    for alias, target in [
        ('float_', 'float64'), ('complex_', 'complex128'),
        ('longfloat', 'longdouble'), ('singlecomplex', 'complex64'),
        ('cfloat', 'complex128'),
    ]:
        if not hasattr(_np, alias) and hasattr(_np, target):
            setattr(_np, alias, getattr(_np, target))
except ImportError:
    pass
