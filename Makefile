CXX ?= c++
web-player: web.cpp spectrum.h
	$(CXX) -std=c++20 -fPIC $(CXXFLAGS) $< -o $@.tmp $$(pkg-config --cflags --libs Qt6WebEngineQuick) -lLayerShellQtInterface -lfftw3f
	mv $@.tmp $@

bridge: bridge.cpp
	$(CXX) -std=c++20 -fPIC $(CXXFLAGS) $< -o $@.tmp $$(pkg-config --cflags --libs Qt6Gui) -lLayerShellQtInterface -lX11 -lXtst -lXext
	mv $@.tmp $@
