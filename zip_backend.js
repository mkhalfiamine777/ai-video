const fs = require('fs');
const archiver = require('archiver');

const output = fs.createWriteStream('backend_colab_ready.zip');
const archive = archiver('zip', { zlib: { level: 9 } });

output.on('close', () => {
    console.log(`✅ تم إنشاء backend_colab_ready.zip بنجاح! حجمه: ${archive.pointer()} bytes`);
    console.log(`ارفع هذا الملف الجديد إلى Colab.`);
});

archive.on('error', (err) => { throw err; });
archive.pipe(output);

// اضافة جميع الملفات باستثناء __pycache__
archive.glob('**/*', {
    cwd: 'backend',
    ignore: ['**/__pycache__/**']
}, { prefix: 'backend' });

archive.finalize();
