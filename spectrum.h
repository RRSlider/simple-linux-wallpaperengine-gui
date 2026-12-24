#pragma once
#include <QJsonArray>
#include <QJsonDocument>
#include <QProcess>
#include <QQuickItem>
#include <cmath>
#include <fftw3.h>

// Only output monitor data is used. Never fall back to a microphone.
class Spectrum : public QObject {
    QProcess monitor;
    QByteArray samples;
    float input[1024];
    fftwf_complex bins[513];
    fftwf_plan plan = fftwf_plan_dft_r2c_1d(1024, input, bins, FFTW_ESTIMATE);
public:
    explicit Spectrum(QQuickItem *root) : QObject(root) {
        if (!plan) return;
        connect(&monitor, &QProcess::readyReadStandardOutput, this, [this, root] {
            samples += monitor.readAllStandardOutput();
            constexpr int size = 1024 * 2 * sizeof(float);
            if (samples.size() < size) return;
            const auto offset = (samples.size()/size - 1)*size;
            float stereo[2048];
            memcpy(stereo, samples.constData()+offset, size);
            samples.remove(0, offset+size);
            QJsonArray levels;
            for (int c=0; c<2; ++c) {
                for (int i=0; i<1024; ++i)
                    input[i] = stereo[2*i+c]*(0.5f-0.5f*std::cos(6.2831853f*i/1024));
                fftwf_execute(plan);
                for (int i=0; i<64; ++i) {
                    float peak=0;
                    for (int j=1+i*8; j<=8+i*8; ++j)
                        peak=std::max(peak,std::hypot(bins[j][0],bins[j][1]));
                    levels.append(std::min(1.f,std::sqrt(peak/256.f)));
                }
            }
            QVariant data(QString::fromUtf8(QJsonDocument(levels).toJson(QJsonDocument::Compact)));
            QMetaObject::invokeMethod(root,"feed",Q_ARG(QVariant,data));
        });
        connect(&monitor,&QProcess::errorOccurred,this,[this]{qWarning()<<"Output monitor unavailable:"<<monitor.errorString();});
        monitor.start("parec",{"--device=@DEFAULT_MONITOR@","--format=float32ne","--channels=2","--rate=32000","--latency-msec=40"});
    }
    ~Spectrum() {
        monitor.disconnect(this);
        if (monitor.state()!=QProcess::NotRunning) { monitor.kill(); monitor.waitForFinished(); }
        if (plan) fftwf_destroy_plan(plan);
    }
};
