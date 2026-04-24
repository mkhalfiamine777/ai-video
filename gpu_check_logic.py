import sys
import torch
try:
    import pynvml
except ImportError:
    pynvml = None

def check_gpu():
    print("      جاري فحص العتاد ...")
    
    # 1. فحص توافر CUDA
    if not torch.cuda.is_available():
        print("      ⚠️  تحذير: لا يوجد GPU متاح — سيعمل النظام ببطء على الـ CPU")
        return True # السماح بالتشغيل ولكن مع تحذير

    try:
        if pynvml:
            pynvml.nvmlInit()
            h    = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(h)
            temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
            
            free_vram = info.free  / 1e9
            total_vram = info.total / 1e9
            
            print(f"      ✓ كرت الشاشة : {torch.cuda.get_device_name(0)}")
            print(f"      ✓ الذاكرة الحرة: {free_vram:.1f}GB من {total_vram:.1f}GB")
            print(f"      ✓ درجة الحرارة: {temp}°C")

            # فحوصات السلامة
            if temp > 82:
                print("\n      ❌ خطأ: درجة حرارة الكرت مرتفعة جداً!")
                print("      يرجى الانتظار حتى تبرد الحرارة دون الـ 75°C")
                return False
                
            if free_vram < 1.0:
                print("\n      ❌ خطأ: ذاكرة VRAM غير كافية للتشغيل!")
                print("      يرجى إغلاق المتصفح (Google Chrome) أو البرامج الثقيلة")
                return False
                
            print("      ✓ فحص السلامة تم بنجاح")
            return True
        else:
            print("      ✓ pynvml غير مثبت — تخطي فحص الحرارة والذاكرة التفصيلي")
            return True
    except Exception as e:
        print(f"      ! خطأ أثناء فحص NVML: {e}")
        return True # السماح بالتشغيل رغم الخطأ في الفحص

if __name__ == "__main__":
    success = check_gpu()
    if not success:
        sys.exit(1)
    sys.exit(0)
