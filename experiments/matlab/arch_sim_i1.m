function [t, y] = arch_sim_i1(model, T, U)
%ARCH_SIM_I1  Instance-1 simulation: like arch_sim.m (bench-feasibility) but the model's own Inport
%   'Interpolate' settings are left untouched (as shipped: AT root inports off, CC default on), which is what
%   Psi-TaLiRo's Instance-1 harness and LLM-Falsifier do (they pass a densely sampled pchip table to sim()).
%   U: [t u1 u2] rows on the 0.05 s grid.
persistent loaded
if isempty(loaded), loaded = containers.Map(); end
if ~isKey(loaded, model)
    load_system(model);
    loaded(model) = true;
end
in = Simulink.SimulationInput(model);
in = in.setExternalInput(U);
in = in.setModelParameter('StopTime', num2str(T), 'SaveOutput', 'on', ...
    'SaveTime', 'on', 'TimeSaveName', 'tout', 'OutputSaveName', 'yout', 'SaveFormat', 'Array', 'ReturnWorkspaceOutputs', 'on', 'SaveState', 'off', ...
    'SignalLogging', 'off');
out = sim(in);
if ~isempty(out.ErrorMessage), error('arch_sim_i1:fail', '%s', out.ErrorMessage); end
t = out.tout;
y = out.yout;
end
