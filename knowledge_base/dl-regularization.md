# Technical scope

During training, dropout independently masks activations and inverted dropout scales the survivors so their expectation stays unchanged. At inference the mask is disabled. This differs from weight decay, which changes the parameter update.
