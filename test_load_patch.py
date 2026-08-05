import keras

# Patch GlorotUniform
org_glorot = keras.initializers.GlorotUniform.__init__
def patched_glorot_init(self, *args, **kwargs):
    kwargs.pop('input_axes', None)
    kwargs.pop('output_axes', None)
    org_glorot(self, *args, **kwargs)
keras.initializers.GlorotUniform.__init__ = patched_glorot_init

# Patch BatchNormalization
org_bn = keras.layers.BatchNormalization.__init__
def patched_bn_init(self, *args, **kwargs):
    kwargs.pop('renorm', None)
    kwargs.pop('renorm_clipping', None)
    kwargs.pop('renorm_momentum', None)
    kwargs.pop('synchronized', None)
    org_bn(self, *args, **kwargs)
keras.layers.BatchNormalization.__init__ = patched_bn_init

# Patch Dense
org_dense = keras.layers.Dense.__init__
def patched_dense_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    org_dense(self, *args, **kwargs)
keras.layers.Dense.__init__ = patched_dense_init

# Patch Conv1D
org_conv1d = keras.layers.Conv1D.__init__
def patched_conv1d_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    org_conv1d(self, *args, **kwargs)
keras.layers.Conv1D.__init__ = patched_conv1d_init

# Patch GlobalAveragePooling1D
org_gap1d = keras.layers.GlobalAveragePooling1D.__init__
def patched_gap1d_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    org_gap1d(self, *args, **kwargs)
keras.layers.GlobalAveragePooling1D.__init__ = patched_gap1d_init

try:
    m = keras.models.load_model('model/best_model.keras')
    print('SUCCESS: Model loaded successfully!')
except Exception as e:
    import traceback
    traceback.print_exc()
