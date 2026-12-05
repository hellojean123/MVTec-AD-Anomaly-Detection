import torch
from anomalib.models.components.stats import MultiVariateGaussian


def oas_covariance(x, epsilon=1e-6):
    """Batched sklearn OAS formula; x: [locations, samples, channels]."""
    n, d = x.shape[-2:]
    centered = x - x.mean(-2, keepdim=True)
    empirical = centered.transpose(-1, -2) @ centered / n
    mu = empirical.diagonal(dim1=-2, dim2=-1).mean(-1)
    alpha = empirical.square().mean((-1, -2))
    denominator = (n + 1) * (alpha - mu.square() / d)
    shrink = torch.where(denominator > 0, ((alpha + mu.square()) / denominator).clamp(max=1), torch.ones_like(mu))
    eye = torch.eye(d, device=x.device, dtype=x.dtype)
    covariance = (1-shrink[:, None, None])*empirical + (shrink*mu)[:, None, None]*eye
    return covariance + epsilon*eye


class OASGaussian(MultiVariateGaussian):
    def __init__(self, epsilon):
        super().__init__()
        self.epsilon = epsilon

    def forward(self, embedding):
        n, d, h, w = embedding.shape
        x = embedding.reshape(n, d, h*w).permute(2, 0, 1)
        self.mean = x.mean(1).T
        self.inv_covariance = torch.linalg.inv(oas_covariance(x, self.epsilon))
        return [self.mean, self.inv_covariance]
