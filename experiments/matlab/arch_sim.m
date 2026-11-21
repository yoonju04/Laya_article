function [t, y] = arch_sim(model, T, U)
%ARCH_SIM  Simulate an ARCH-COMP FALS Simulink model with a piecewise-constant external input.
%   model : 'Autotrans_shift' (AT) or 'cars' (CC), must be on the MATLAB path / cwd
%   T     : stop time [s]
%   U     : [t u1 u2 ...] rows at the segment starts (first row t = 0); root Inports have
%           interpolation switched off (ARCH-COMP instance 2: no interpolation at the input ports),
%           so each value is held until the next row (zero-order hold).
%   Returns the solver time vector t and the root outport matrix y (SaveFormat Array).
%   Autotrans_shift loads sldemo_autotrans_data.mat from its model workspace: this must be the OLD imperial-unit
%   file (vehicledata = [3.23 40 0.02 1 12.09 0], nevec in rpm). The file shipped with the R2026b example is SI
%   (wheel radius 0.3048 m, rad/s) and silently gives a broken model (rpm stuck at 1000, v < 5).
%   cars.mdl saves as t / y in Dataset format by default, so the save names are forced here.
persistent prepared
if isempty(prepared), prepared = containers.Map(); end
if ~isKey(prepared, model)
    load_system(model);
    ports = find_system(model, 'SearchDepth', 1, 'BlockType', 'Inport');
    for k = 1:numel(ports)
        set_param(ports{k}, 'Interpolate', 'off');
    end
    prepared(model) = true;
end
in = Simulink.SimulationInput(model);
in = in.setExternalInput(U);   % also turns LoadExternalInput on; setting it again as a model parameter errors (R2026b)
in = in.setModelParameter('StopTime', num2str(T), 'SaveOutput', 'on', ...
    'SaveTime', 'on', 'TimeSaveName', 'tout', 'OutputSaveName', 'yout', 'SaveFormat', 'Array', 'ReturnWorkspaceOutputs', 'on', 'SaveState', 'off', ...
    'SignalLogging', 'off');
out = sim(in);
if ~isempty(out.ErrorMessage), error('arch_sim:fail', '%s', out.ErrorMessage); end
t = out.tout;
y = out.yout;
end
