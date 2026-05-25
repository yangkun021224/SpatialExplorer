#!/usr/bin/env python3
"""Quick verification test for commot and cytospace fixes"""

import sys
import traceback

def test_commot():
    """Test commot import and basic functionality"""
    try:
        import commot
        print("✅ commot: Import successful")

        # Test that the fixed functions exist
        from commot._optimal_transport._usot import uot, usot
        print("✅ commot: Core functions accessible")

        return True
    except Exception as e:
        print(f"❌ commot: {e}")
        traceback.print_exc()
        return False

def test_cytospace():
    """Test cytospace import and basic functionality"""
    try:
        import cytospace
        print("✅ cytospace: Import successful")

        # Test that the fixed module exists
        from cytospace.linear_assignment_solvers import match_solution
        print("✅ cytospace: Linear assignment solver accessible")

        return True
    except Exception as e:
        print(f"❌ cytospace: {e}")
        traceback.print_exc()
        return False

def test_celloracle():
    """Test celloracle in isolated environment"""
    import subprocess
    try:
        result = subprocess.run(
            ['/home/indulge/envs/celloracle_env/bin/python', '-c',
             'import celloracle; print("celloracle version:", celloracle.__version__)'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            print(f"✅ celloracle: {result.stdout.strip()}")
            return True
        else:
            print(f"❌ celloracle: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ celloracle: {e}")
        return False

def test_scenicplus():
    """Test scenicplus in isolated environment"""
    import subprocess
    try:
        result = subprocess.run(
            ['/home/indulge/envs/scenicplus_env/bin/python', '-c',
             'import scenicplus; print("scenicplus version:", scenicplus.__version__)'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            print(f"✅ scenicplus: {result.stdout.strip()}")
            return True
        else:
            print(f"❌ scenicplus: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ scenicplus: {e}")
        return False

if __name__ == '__main__':
    print("=" * 60)
    print("Testing Fixed Python Tools")
    print("=" * 60)

    results = {
        'commot': test_commot(),
        'cytospace': test_cytospace(),
        'celloracle': test_celloracle(),
        'scenicplus': test_scenicplus()
    }

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)

    passed = sum(results.values())
    total = len(results)

    for tool, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{tool:15s} {status}")

    print(f"\nTotal: {passed}/{total} PASS ({100*passed/total:.1f}%)")

    sys.exit(0 if passed == total else 1)
